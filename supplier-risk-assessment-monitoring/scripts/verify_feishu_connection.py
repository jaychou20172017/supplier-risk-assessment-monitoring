"""Read only table/field metadata. Never reads records or uploads local data."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote, urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[1]
API = 'https://open.feishu.cn/open-apis'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def error_detail(result, path, token=None):
    message = str(result.get('msg', '未提供错误说明'))
    for value in (token, os.environ.get('FEISHU_APP_SECRET'), os.environ.get('FEISHU_APP_ID')):
        if value:
            message = message.replace(value, '[已隐藏]')
    message = re.sub(r'[\r\n\x00-\x1f]', ' ', message)[:500]
    # Exclude query strings, request bodies, headers and arbitrary response data.
    endpoint = path.split('?')[0]
    return f'接口 {endpoint}；错误码 {result.get("code", "未知")}；说明 {message}'


def request(path, token=None, body=None, method=None):
    headers = {'Content-Type': 'application/json; charset=utf-8'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = Request(API + path, headers=headers,
                  data=json.dumps(body).encode() if body is not None else None, method=method)
    try:
        with build_opener(NoRedirect).open(req, timeout=30) as response:
            result = json.load(response)
    except HTTPError as exc:
        try:
            failure = json.loads(exc.read(65536))
            if not isinstance(failure, dict):
                failure = {}
        except (ValueError, OSError):
            failure = {}
        raise ValueError(f'飞书 HTTP 状态 {exc.code}；' + error_detail(failure, path, token)) from None
    except URLError:
        raise ValueError('无法连接飞书，请检查网络') from None
    if result.get('code') != 0:
        raise ValueError(error_detail(result, path, token))
    return result


def pages(path, token):
    items, seen, cursor = [], set(), None
    for _ in range(100):
        params = {'page_size': 100}
        if cursor:
            params['page_token'] = cursor
        data = request(path + '?' + urlencode(params), token)['data']
        items.extend(data.get('items', []))
        if not data.get('has_more'):
            return items
        cursor = data.get('page_token')
        if not cursor or cursor in seen:
            raise ValueError('分页标识缺失或重复，停止验证')
        seen.add(cursor)
    raise ValueError('超过分页上限，停止验证')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mapping', type=Path, default=ROOT / 'references/feishu-field-mapping.json')
    args = parser.parse_args()
    config = json.loads(args.mapping.read_text(encoding='utf-8'))
    app_id = os.environ.get('FEISHU_APP_ID', '').strip()
    secret = os.environ.get('FEISHU_APP_SECRET', '').strip()
    if not app_id or not secret:
        raise ValueError('请在本机配置 FEISHU_APP_ID 和 FEISHU_APP_SECRET；不要发到聊天中')
    url = urlparse(config['base_url'])
    match = re.fullmatch(r'/base/([A-Za-z0-9]+)', url.path.rstrip('/'))
    if url.scheme != 'https' or not url.hostname or not url.hostname.endswith('.feishu.cn') or not match:
        raise ValueError('配置必须是飞书 /base/ 地址；知识库地址需要先解析，不能猜测 token')
    prefix = '/bitable/v1/apps/' + quote(match[1], safe='')
    token = request('/auth/v3/tenant_access_token/internal', body={'app_id': app_id, 'app_secret': secret})['tenant_access_token']
    request(prefix, token)
    tables = {t['table_id']: t for t in pages(prefix + '/tables', token)}
    checks = []
    for label, table in config['tables'].items():
        tid = table['table_id']
        if tid not in tables:
            checks.append({'table': label, 'accessible': False})
            continue
        fields = pages(prefix + '/tables/' + quote(tid, safe='') + '/fields', token)
        expected = set(table['fields'].values()) | {table['key']}
        actual = {f['field_name'] for f in fields}
        checks.append({'table': label, 'accessible': True, 'missing_fields': sorted(expected - actual),
                       'field_types': {f['field_name']: f['type'] for f in fields}})
    ok = all(c['accessible'] and not c.get('missing_fields') for c in checks)
    print(json.dumps({'connection_verified': ok, 'tables': checks, 'records_read': False,
                      'data_uploaded': False}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
