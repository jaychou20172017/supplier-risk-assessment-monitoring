import json
import sqlite3
import unittest
from pathlib import Path
from preview_feishu_sync import build, timestamp


class PreviewTests(unittest.TestCase):
    def test_preserves_evidence_and_review_fields(self):
        db = sqlite3.connect(':memory:')
        db.row_factory = sqlite3.Row
        self.addCleanup(db.close)
        db.executescript('CREATE TABLE suppliers(id,data); CREATE TABLE queue(task_id,supplier_id,snapshot,result,checked_at); CREATE TABLE events(supplier_id,event_key,version,data,found_at,unread);')
        supplier = {'supplier_id': '001', 'name': '测试供应商', 'critical': 'yes', 'enabled': 'no'}
        result = {'coverage': {'news': {'status': 'checked', 'note': '仅部分覆盖'}}, 'identity_status': 'uncertain'}
        event = {'category': 'news', 'level': 'high', 'verification': 'pending', 'summary': '待核实线索', 'source': '测试来源', 'url': 'https://example.com', 'event_date': '2026-01-01', 'reason': '主体未确认'}
        db.execute('INSERT INTO suppliers VALUES (?,?)', ('001', json.dumps(supplier)))
        db.execute('INSERT INTO queue VALUES (?,?,?,?,?)', (1, '001', json.dumps(supplier), json.dumps(result), '2026-01-02T12:00:00+08:00'))
        for version in (1, 2):
            db.execute('INSERT INTO events VALUES (?,?,?,?,?,?)', ('001', 'same:key', version, json.dumps(event), '2026-01-02T12:00:00+08:00', 1))
        mapping = json.loads((Path(__file__).resolve().parents[1] / 'references/feishu-field-mapping.json').read_text())
        preview = build(db, mapping)
        self.assertEqual(preview['counts'], {'suppliers': 1, 'checks': 1, 'events': 2})
        records = preview['tables']['events']['records']
        self.assertNotEqual(records[0]['fields']['事件编号'], records[1]['fields']['事件编号'])
        fields = records[0]['fields']
        self.assertEqual(fields['核实状态'], '待核实')
        self.assertEqual(json.loads(fields['事件摘要']), event)
        self.assertNotIn('发布日期', fields)
        self.assertNotIn('处理状态', fields)
        self.assertNotIn('处理备注', fields)
        self.assertEqual(preview['tables']['checks']['records'][0]['fields']['覆盖情况'], '部分')
        self.assertFalse(preview['data_uploaded'])

    def test_timezone(self):
        self.assertEqual(timestamp('2026-01-01'), timestamp('2026-01-01T00:00:00+08:00'))
        self.assertIsNone(timestamp('unknown'))


if __name__ == '__main__':
    unittest.main()
