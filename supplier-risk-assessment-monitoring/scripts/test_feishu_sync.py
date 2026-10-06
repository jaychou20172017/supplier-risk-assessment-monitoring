import copy
import unittest
import json
import tempfile
import io
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import sync_feishu
from sync_feishu import apply_table

class SyncTests(unittest.TestCase):
    def test_invalid_last_table_stops_before_any_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'references').mkdir()
            tables = {name: {'table_id': 'tbl' + name, 'key': '编号'} for name in ('suppliers', 'checks', 'events')}
            config = {'sync_enabled': True, 'base_url': 'https://my.feishu.cn/base/abc', 'tables': tables}
            (root / 'references/feishu-field-mapping.json').write_text(json.dumps(config))
            preview = root / 'preview.json'
            preview.write_text(json.dumps({'tables': {name: {'table_id': table['table_id'], 'records': [{'fields': {'编号': '1'}}]} for name, table in tables.items()}}))
            duplicate = [{'record_id': str(i), 'fields': {'编号': '1'}} for i in range(2)]
            with patch.object(sync_feishu, 'ROOT', root), patch('sys.argv', ['sync', '--preview', str(preview), '--execute']), patch.dict('os.environ', {'FEISHU_APP_ID': 'test', 'FEISHU_APP_SECRET': 'test'}), patch.object(sync_feishu, 'request', return_value={'tenant_access_token': 'test'}) as request, patch.object(sync_feishu, 'read_records', side_effect=[[], [], duplicate]):
                with self.assertRaises(ValueError):
                    sync_feishu.main()
            self.assertEqual(request.call_count, 1)  # Authentication only.
            self.assertFalse((root / 'local-state').exists())

    def run_cli(self, flags):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'references').mkdir()
            config = {'sync_enabled': False, 'base_url': 'https://my.feishu.cn/base/abc', 'tables': {'suppliers': {'table_id': 'tbl1', 'key': '编号'}}}
            (root / 'references/feishu-field-mapping.json').write_text(json.dumps(config))
            preview = root / 'preview.json'
            preview.write_text(json.dumps({'tables': {'suppliers': {'table_id': 'tbl1', 'records': [{'fields': {'编号': '1'}}]}}}))
            output = io.StringIO()
            with patch.object(sync_feishu, 'ROOT', root), patch('sys.argv', ['sync', '--preview', str(preview)] + flags), patch.dict('os.environ', {'FEISHU_APP_ID': 'test', 'FEISHU_APP_SECRET': 'test'}), patch.object(sync_feishu, 'request', return_value={'tenant_access_token': 'test'}) as request, patch.object(sync_feishu, 'read_records', return_value=[{'record_id': 'a', 'fields': {'编号': '1'}}]) as read, redirect_stdout(output):
                if flags == ['--execute']:
                    with self.assertRaises(ValueError):
                        sync_feishu.main()
                else:
                    sync_feishu.main()
            self.assertFalse((root / 'local-state').exists())
            return output.getvalue(), request.call_count, read.call_count

    def test_online_check_never_mutates_disabled_sync(self):
        output, requests, reads = self.run_cli(['--check-online'])
        self.assertEqual(requests, 1)  # Authentication only.
        self.assertEqual(reads, 1)
        result = json.loads(output)
        self.assertFalse(result['data_uploaded'])
        self.assertEqual(result['counts']['suppliers']['unchanged'], 1)

    def test_disabled_execute_stops_before_network(self):
        _, requests, reads = self.run_cli(['--execute'])
        self.assertEqual((requests, reads), (0, 0))

    def test_default_is_offline(self):
        _, requests, reads = self.run_cli([])
        self.assertEqual((requests, reads), (0, 0))

    def test_1000_unchanged_records_no_writes(self):
        records = [{'fields': {'编号': str(i), '名称': '模拟供应商'}} for i in range(1000)]
        remote = [{'record_id': str(i), **copy.deepcopy(r)} for i, r in enumerate(records)]
        def no_write(*args):
            self.fail('unchanged records must not be written')
        result = apply_table(records, '编号', lambda: remote, no_write, lambda _: None, 'suppliers')
        self.assertEqual(result['unchanged'], 1000)

    def test_timeout_rerun_does_not_duplicate(self):
        remote = []
        candidate = [{'fields': {'编号': '1'}}]
        def write_then_timeout(item, fields):
            remote.append({'record_id': 'a', 'fields': fields})
            raise OSError('timeout')
        with self.assertRaises(OSError):
            apply_table(candidate, '编号', lambda: copy.deepcopy(remote), write_then_timeout, lambda _: None, 'checks')
        def no_write(*args):
            self.fail('must not duplicate committed record')
        self.assertEqual(apply_table(candidate, '编号', lambda: remote, no_write, lambda _: None, 'checks')['unchanged'], 1)

    def test_concurrent_change_stops(self):
        calls = []
        def fetch():
            calls.append(1)
            return [{'record_id': 'a', 'fields': {'编号': '1', '摘要': '旧' if len(calls) == 1 else '他人修改'}}]
        def no_write(*args):
            self.fail('must preserve concurrent edits')
        with self.assertRaises(ValueError):
            apply_table([{'fields': {'编号': '1', '摘要': '目标'}}], '编号', fetch, no_write, lambda _: None, 'checks')

    def test_incremental_rerun_preserves_notes(self):
        remote = [{'record_id': 'old', 'fields': {'编号': '1', '摘要': '旧', '处理备注': '人工'}}]
        records = [{'fields': {'编号': '1', '摘要': '新'}}, {'fields': {'编号': '2'}}]
        def fetch():
            return copy.deepcopy(remote)
        def write(item, fields):
            if item['action'] == 'create':
                remote.append({'record_id': 'new', 'fields': fields})
            else:
                remote[0]['fields'].update(fields)
        result = apply_table(records, '编号', fetch, write, lambda _: None, 'checks')
        self.assertEqual(result, {'create': 1, 'update': 1, 'unchanged': 0})
        self.assertEqual(remote[0]['fields']['处理备注'], '人工')
        self.assertEqual(apply_table(records, '编号', fetch, write, lambda _: None, 'checks')['unchanged'], 2)
        self.assertEqual(len(remote), 2)

if __name__ == '__main__':
    unittest.main()
