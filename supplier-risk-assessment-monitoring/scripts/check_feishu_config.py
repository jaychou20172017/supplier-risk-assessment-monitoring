"""Offline readiness check only: no network, credentials output, or uploads."""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlparse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mapping', type=Path, default=Path(__file__).resolve().parents[1] / 'references' / 'feishu-field-mapping.json')
    args = parser.parse_args()
    data = json.loads(args.mapping.read_text(encoding='utf-8'))
    url = urlparse(data['base_url'])
    errors = []
    if url.scheme != 'https' or not url.hostname or not url.hostname.endswith('.feishu.cn'):
        errors.append('目标必须为 HTTPS 飞书地址')
    if not isinstance(data.get('sync_enabled'), bool):
        errors.append('sync_enabled 必须为布尔值')
    ids = []
    for name in ('suppliers', 'checks', 'events'):
        table = data['tables'][name]
        ids.append(table['table_id'])
        if not table['table_id'].startswith('tbl') or not table.get('key'):
            errors.append(f'{name} 缺少有效表ID或唯一键')
        if len(set(table['fields'].values())) != len(table['fields']):
            errors.append(f'{name} 字段映射重复')
    if len(set(ids)) != 3:
        errors.append('三个表ID必须不同')
    credentials = {key: bool(os.environ.get(key, '').strip()) for key in ('FEISHU_APP_ID', 'FEISHU_APP_SECRET')}
    print(json.dumps({'offline_config_valid': not errors, 'errors': errors,
                      'credential_variables_present': credentials,
                      'sync_enabled': data.get('sync_enabled'),
                      'online_connection_verified': False,
                      'data_uploaded': False}, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
