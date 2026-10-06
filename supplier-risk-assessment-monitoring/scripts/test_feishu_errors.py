import os
import unittest
from unittest.mock import patch
from verify_feishu_connection import error_detail, request
from urllib.error import HTTPError
from io import BytesIO


class ErrorTests(unittest.TestCase):
    def test_redacts_secrets_and_omits_query(self):
        with patch.dict(os.environ, {'FEISHU_APP_SECRET': 'private-secret'}):
            value = error_detail({'code': 42, 'msg': 'private-secret access-token\nfailed', 'data': 'do not print'}, '/test?private=123', 'access-token')
        self.assertNotIn('private-secret', value)
        self.assertNotIn('access-token', value)
        self.assertNotIn('private=123', value)
        self.assertNotIn('do not print', value)

    def test_http_400_contains_api_code(self):
        error = HTTPError('https://open.feishu.cn/test', 400, 'Bad Request', {}, BytesIO(b'{"code":1254000,"msg":"invalid request"}'))
        with patch('verify_feishu_connection.build_opener') as opener:
            opener.return_value.open.side_effect = error
            with self.assertRaisesRegex(ValueError, '1254000.*invalid request'):
                request('/test')


if __name__ == '__main__':
    unittest.main()
