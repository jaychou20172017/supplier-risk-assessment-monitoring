"""Read remote records and produce a local plan; never create/update/delete records."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse, quote, urlencode
from verify_feishu_connection import request, ROOT


def normalize(value):
    if isinstance(value, list) and all(isinstance(v, dict) and 'text' in v for v in value):
        return ''.join(v['text'] for v in value)
    return value


def blank_record(fields):
    # False checkboxes and zero numbers are meaningful data, not blank values.
    return all(normalize(value) is None or normalize(value) == '' or value == []
               for value in fields.values())


def equivalent(actual, expected):
    actual = normalize(actual)
    # URL display labels can be rewritten by Feishu; the evidence target is the link.
    if isinstance(expected, dict) and 'link' in expected:
        return isinstance(actual, dict) and actual.get('link') == expected['link']
    # Feishu omits empty text cells from responses. Preserve 0 and False.
    if expected == '' and isinstance(expected, str):
        return actual is None or actual == ''
    return actual == expected


def compare(local, remote, key):
    index = {}
    ignored = 0
    for record in remote:
        fields = record['fields']
        if blank_record(fields):
            ignored += 1
            continue
        value = normalize(fields.get(key))
        if not isinstance(value, str) or not value:
            raise ValueError(f'远端记录 {record.get("record_id", "未知")} 的字段“{key}”为空或非文本，但其他字段有内容；请补充文本编号后再对比')
        if value in index:
            raise ValueError('远端存在重复唯一键，停止对比')
        index[value] = record
    plan, seen = [], set()
    for record in local:
        fields = record['fields']
        value = fields[key]
        if value in seen:
            raise ValueError('本地存在重复唯一键，停止对比')
        seen.add(value)
        old = index.get(value)
        if old is None:
            plan.append({'key': value, 'action': 'create', 'fields': fields})
            continue
        changes = {k: v for k, v in fields.items() if not equivalent(old['fields'].get(k), v)}
        plan.append({'key': value, 'action': 'update' if changes else 'unchanged',
                     'record_id': old['record_id'], 'fields': changes})
    return {'items': plan, 'remote_only_count': len(set(index) - seen), 'ignored_blank_records': ignored,
            'counts': {action: sum(p['action'] == action for p in plan) for action in ('create', 'update', 'unchanged')}}


def read_records(path, token):
    records, seen, cursor = [], set(), None
    for _ in range(1000):
        query = {'page_size': 500}
        if cursor:
            query['page_token'] = cursor
        data = request(path + '/search?' + urlencode(query), token, {'automatic_fields': False})['data']
        records.extend(data.get('items', []))
        if not data.get('has_more'):
            return records
        cursor = data.get('page_token')
        if not cursor or cursor in seen:
            raise ValueError('远端分页异常，停止对比')
        seen.add(cursor)
    raise ValueError('超过分页上限，停止对比')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--mapping', type=Path, default=ROOT / 'references/feishu-field-mapping.json')
    args = parser.parse_args()
    config = json.loads(args.mapping.read_text(encoding='utf-8'))
    preview = json.loads(args.preview.read_text(encoding='utf-8'))
    for name, table in config['tables'].items():
        if preview['tables'][name]['table_id'] != table['table_id']:
            raise ValueError('预览目标表与当前配置不同')
    app_id, secret = (os.environ.get(k, '').strip() for k in ('FEISHU_APP_ID', 'FEISHU_APP_SECRET'))
    if not app_id or not secret:
        raise ValueError('请在当前终端配置飞书凭据')
    url = urlparse(config['base_url'])
    match = re.fullmatch(r'/base/([A-Za-z0-9]+)', url.path.rstrip('/'))
    if url.scheme != 'https' or not url.hostname or not url.hostname.endswith('.feishu.cn') or not match:
        raise ValueError('无效的飞书目标表地址')
    token = request('/auth/v3/tenant_access_token/internal', body={'app_id': app_id, 'app_secret': secret})['tenant_access_token']
    tables = {}
    for name, table in config['tables'].items():
        path = '/bitable/v1/apps/' + quote(match[1], safe='') + '/tables/' + quote(table['table_id'], safe='') + '/records'
        remote = read_records(path, token)
        tables[name] = compare(preview['tables'][name]['records'], remote, table['key'])
    report = {'mode': 'read_only_comparison', 'data_uploaded': False, 'tables': tables,
              'notes': ['仅为当前读取时点的差异，不执行同步；远端多余记录不删除。', '预览未包含的人工字段保持不变。']}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'counts': {k: v['counts'] for k, v in tables.items()},
                      'changed_fields': {k: [list(item['fields']) for item in v['items'] if item['action'] == 'update'] for k, v in tables.items()},
                      'data_uploaded': False}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
