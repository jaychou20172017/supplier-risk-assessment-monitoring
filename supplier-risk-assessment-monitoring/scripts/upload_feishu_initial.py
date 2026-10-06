"""Create only the authorized initial five records; skip identical existing records."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse, quote
from verify_feishu_connection import ROOT, request
from compare_feishu_sync import read_records, compare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', type=Path, required=True)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    config = json.loads((ROOT / 'references/feishu-field-mapping.json').read_text(encoding='utf-8'))
    preview = json.loads(args.preview.read_text(encoding='utf-8'))
    expected = {'suppliers': 1, 'checks': 1, 'events': 3}
    if set(preview['tables']) != set(expected) or any(len(preview['tables'][k]['records']) != n for k, n in expected.items()):
        raise ValueError('仅允许本次授权的1家供应商、1条检查、3条事件')
    if not args.execute:
        print('本地演练通过；未联网、未上传。实际执行需 --execute。')
        return
    app_id, secret = (os.environ.get(k, '').strip() for k in ('FEISHU_APP_ID', 'FEISHU_APP_SECRET'))
    if not app_id or not secret:
        raise ValueError('请在配置凭据的原终端执行；勿发送Secret')
    url = urlparse(config['base_url'])
    match = re.fullmatch(r'/base/([A-Za-z0-9]+)', url.path.rstrip('/'))
    if url.scheme != 'https' or not url.hostname or not url.hostname.endswith('.feishu.cn') or not match:
        raise ValueError('无效目标表')
    token = request('/auth/v3/tenant_access_token/internal', body={'app_id': app_id, 'app_secret': secret})['tenant_access_token']
    plans = []
    for name, table in config['tables'].items():
        if table['table_id'] != preview['tables'][name]['table_id']:
            raise ValueError('预览与目标表不一致')
        path = '/bitable/v1/apps/' + quote(match[1], safe='') + '/tables/' + quote(table['table_id'], safe='') + '/records'
        plan = compare(preview['tables'][name]['records'], read_records(path, token), table['key'])
        if plan['counts']['update']:
            raise ValueError(f'{name} 已有同编号但内容不同的记录，停止；本工具不覆盖已有记录')
        plans.append((name, table, path, plan))
    for name, table, path, plan in plans:
        created = 0
        for item in plan['items']:
            if item['action'] != 'create':
                continue
            # Re-read immediately before creating; never retry a timed-out POST blindly.
            current = compare([{'fields': item['fields']}], read_records(path, token), table['key'])['items'][0]
            if current['action'] == 'update':
                raise ValueError('远端已变化，停止上传')
            if current['action'] == 'unchanged':
                continue
            fields = dict(item['fields'])
            if name == 'events':
                fields['处理状态'] = '待处理'
            request(path, token, {'fields': fields})
            created += 1
        verification = compare(preview['tables'][name]['records'], read_records(path, token), table['key'])
        if verification['counts']['create'] or verification['counts']['update']:
            differences = [list(item['fields']) for item in verification['items'] if item['action'] == 'update']
            raise ValueError(f'{name} 上传后核对未通过；缺失记录数={verification["counts"]["create"]}，差异字段={differences}。请先只读对比，不要重复全量导入')
        print(json.dumps({'table': name, 'created': created, 'verified': True}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
