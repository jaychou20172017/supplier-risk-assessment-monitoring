"""General incremental sync; defaults to offline validation. Single executing computer only."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse, quote
from compare_feishu_sync import compare, read_records, normalize
from verify_feishu_connection import request, ROOT


PROTECTED = {'处理状态', '处理备注'}


def validate(preview, config):
    if set(preview['tables']) != set(config['tables']):
        raise ValueError('预览数据表与配置不一致')
    for name, table in config['tables'].items():
        candidate = preview['tables'][name]
        if candidate['table_id'] != table['table_id']:
            raise ValueError('目标表ID不一致')
        for record in candidate['records']:
            if PROTECTED & set(record['fields']):
                raise ValueError('候选字段不得包含人工处理状态或备注')
            key = record['fields'].get(table['key'])
            if not isinstance(key, str) or not key:
                raise ValueError('本地唯一编号缺失或非文本')
        compare(candidate['records'], [], table['key'])


def apply_table(records, key, fetch, write, journal, name):
    initial = fetch()
    plan = compare(records, initial, key)
    baseline = {normalize(r['fields'].get(key)): r for r in initial if normalize(r['fields'].get(key))}
    result = {'create': 0, 'update': 0, 'unchanged': 0}
    for candidate, item in zip(records, plan['items']):
        if item['action'] == 'unchanged':
            result['unchanged'] += 1
            continue
        current_records = fetch()
        fresh = compare([candidate], current_records, key)['items'][0]
        if fresh['action'] == 'unchanged':
            result['unchanged'] += 1
            continue
        if fresh != item:
            raise ValueError('远端在预览后变化，停止本轮写入；重新比较后再执行')
        if item['action'] == 'update':
            current_record = next(r for r in current_records if r['record_id'] == item['record_id'])
            original = baseline[item['key']]
            if any(normalize(current_record['fields'].get(k)) != normalize(original['fields'].get(k)) for k in candidate['fields']):
                raise ValueError('待更新字段已被其他人修改，停止本轮写入')
        fields = dict(fresh['fields'])
        if fresh['action'] == 'create' and name == 'events':
            fields['处理状态'] = '待处理'
        entry = {'table': name, 'key': item['key'], 'action': item['action']}
        journal({**entry, 'status': 'attempting'})
        # On timeout, stop. Next run reads server state before deciding to retry.
        write(fresh, fields)
        check = compare([candidate], fetch(), key)['items'][0]
        if check['action'] != 'unchanged':
            raise ValueError('写入后验证失败；保留日志并先检查远端，不盲目重试')
        journal({**entry, 'status': 'verified'})
        result[item['action']] += 1
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--execute', action='store_true')
    mode.add_argument('--check-online', action='store_true', help='只读取远端并比较，不上传')
    parser.add_argument('--journal', type=Path, default=ROOT / 'local-state/feishu-sync.ndjson')
    args = parser.parse_args()
    config = json.loads((ROOT / 'references/feishu-field-mapping.json').read_text(encoding='utf-8'))
    preview = json.loads(args.preview.read_text(encoding='utf-8'))
    validate(preview, config)
    if not args.execute and not args.check_online:
        print('离线验证通过；没有联网或上传。')
        return
    if args.execute and config.get('sync_enabled') is not True:
        raise ValueError('周期同步尚未启用；需要明确上传范围及更新权限后再启用')
    app_id, secret = (os.environ.get(k, '').strip() for k in ('FEISHU_APP_ID', 'FEISHU_APP_SECRET'))
    if not app_id or not secret:
        raise ValueError('当前终端缺少飞书凭据')
    url = urlparse(config['base_url'])
    match = re.fullmatch(r'/base/([A-Za-z0-9]+)', url.path.rstrip('/'))
    if url.scheme != 'https' or not url.hostname or not url.hostname.endswith('.feishu.cn') or not match:
        raise ValueError('目标地址无效')
    token = request('/auth/v3/tenant_access_token/internal', body={'app_id': app_id, 'app_secret': secret})['tenant_access_token']
    if args.check_online:
        counts = {}
        for name, table in config['tables'].items():
            path = '/bitable/v1/apps/' + quote(match[1], safe='') + '/tables/' + quote(table['table_id'], safe='') + '/records'
            counts[name] = compare(preview['tables'][name]['records'], read_records(path, token), table['key'])['counts']
        print(json.dumps({'counts': counts, 'records_read': True, 'data_uploaded': False}, ensure_ascii=False))
        return
    # Validate every remote table before the first mutation. Re-read below still
    # protects against later changes; this is not a cross-table transaction.
    for name, table in config['tables'].items():
        path = '/bitable/v1/apps/' + quote(match[1], safe='') + '/tables/' + quote(table['table_id'], safe='') + '/records'
        compare(preview['tables'][name]['records'], read_records(path, token), table['key'])
    args.journal.parent.mkdir(parents=True, exist_ok=True)
    def journal(entry):
        with args.journal.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(entry, ensure_ascii=False) + '\n')
    for name, table in config['tables'].items():
        path = '/bitable/v1/apps/' + quote(match[1], safe='') + '/tables/' + quote(table['table_id'], safe='') + '/records'
        def write(item, fields):
            if item['action'] == 'create':
                request(path, token, {'fields': fields})
            else:
                request(path + '/' + quote(item['record_id'], safe=''), token, {'fields': fields}, method='PUT')
        result = apply_table(preview['tables'][name]['records'], table['key'], lambda: read_records(path, token), write, journal, name)
        print(json.dumps({'table': name, 'verified': result}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
