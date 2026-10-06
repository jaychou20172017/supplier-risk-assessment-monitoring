"""Read Feishu suppliers into a review Excel; never changes local state or remote records."""
import argparse
import json
import os
import re
import sys
from urllib.parse import urlparse, quote
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment
from compare_feishu_sync import compare, normalize, read_records, blank_record
from verify_feishu_connection import ROOT, request


def supplier_rows(remote, table):
    compare([], remote, table['key'])  # Reject ambiguous or duplicate keys.
    rows = []
    for record in remote:
        fields = record['fields']
        if blank_record(fields):
            continue
        row = []
        for internal, label in table['fields'].items():
            value = normalize(fields.get(label))
            if value is None:
                value = ''
            if not isinstance(value, str):
                raise ValueError(f'{label} 不是文本，请先核对远端字段类型')
            if internal in ('critical', 'enabled'):
                options = table['boolean_options']
                if value not in (options['yes'], options['no']):
                    raise ValueError(f'{label} 缺失或选项不明确，停止导出')
                value = 'yes' if value == options['yes'] else 'no'
            if internal in ('supplier_id', 'name', 'country') and not value.strip():
                raise ValueError(f'{label} 缺失，停止导出')
            row.append(value)
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('输出文件已存在，请指定新文件名，避免覆盖')
    config = json.loads((ROOT / 'references/feishu-field-mapping.json').read_text(encoding='utf-8'))
    url = urlparse(config['base_url'])
    match = re.fullmatch(r'/base/([A-Za-z0-9]+)', url.path.rstrip('/'))
    if url.scheme != 'https' or not url.hostname or not url.hostname.endswith('.feishu.cn') or not match:
        raise ValueError('飞书目标地址无效')
    app_id, secret = (os.environ.get(k, '').strip() for k in ('FEISHU_APP_ID', 'FEISHU_APP_SECRET'))
    if not app_id or not secret:
        raise ValueError('当前终端缺少飞书凭据')
    token = request('/auth/v3/tenant_access_token/internal', body={'app_id': app_id, 'app_secret': secret})['tenant_access_token']
    table = config['tables']['suppliers']
    path = '/bitable/v1/apps/' + quote(match[1], safe='') + '/tables/' + quote(table['table_id'], safe='') + '/records'
    rows = supplier_rows(read_records(path, token), table)
    wb = Workbook()
    ws = wb.active
    ws.title = '供应商输入'
    ws.append(list(table['fields'].values()))
    for row in rows:
        ws.append(row)
    for row in ws:
        for cell in row:
            cell.data_type = 's'
            cell.number_format = '@'
            cell.font = Font(name='宋体', bold=cell.row == 1)
            cell.alignment = Alignment(wrap_text=True)
            ws.column_dimensions[cell.column_letter].width = 26
    ws.freeze_panes = 'A2'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as stream:
        wb.save(stream)
    print(json.dumps({'supplier_count': len(rows), 'records_read': True, 'data_uploaded': False, 'local_state_changed': False}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
