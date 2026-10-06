import csv
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
import monitor as m


class Workflow(unittest.TestCase):
    def test_month_boundary(self):
        self.assertEqual(m.add_months(dt.date(2024, 1, 31), 1), dt.date(2024, 2, 29))
        self.assertEqual(m.add_months(dt.date(2025, 12, 31), 3), dt.date(2026, 3, 31))

    def test_resume_dedup_history_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = m.connect(tmp)
            try:
                path = Path(tmp) / 'suppliers.csv'
                def write(rows):
                    with path.open('w', newline='', encoding='utf-8') as f:
                        w = csv.DictWriter(f, fieldnames=m.FIELDS)
                        w.writeheader()
                        w.writerows(rows)
                row = dict(zip(m.FIELDS, ['S1','Example','US','123','','','Buyer','no','yes']))
                write([row])
                self.assertEqual(m.import_rows(db,path)['imported'],1)
                write([row,{**row,'supplier_id':'S2'}])
                with self.assertRaises(ValueError): m.import_rows(db,path)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM suppliers').fetchone()[0],1)
                task=m.start(db,False)['task_id']
                with self.assertRaises(ValueError): m.report_input(db,Path(tmp)/'report')
                self.assertEqual(m.start(db,True)['resumed'],task)
                event={'event_key':'CASE:123','category':'news','summary':'Test only','level':'medium',
                       'verification':'confirmed','event_date':'unknown','source':'test',
                       'url':'https://example.org/1','reason':'test','recommendation':'review'}
                result={'task_id':task,'supplier_id':'S1','identity_status':'confirmed','identity_basis':'test',
                        'coverage':{c:{'status':'unavailable','sources':[],'note':'test unavailable'} for c in m.CATEGORIES},'events':[event]}
                file=Path(tmp)/'results.json'
                def save(): file.write_text(json.dumps([result]),encoding='utf-8')
                save()
                self.assertEqual(m.record(db,file)['new_alerts'],1)
                self.assertEqual(m.record(db,file)['new_alerts'],0)
                self.assertFalse(m.status(db)['due'])
                metadata=m.report_input(db,Path(tmp)/'report')
                self.assertEqual(metadata['checked_suppliers'],1)
                exported=json.loads((Path(tmp)/'report/检查结果.json').read_text())
                self.assertEqual(exported[0]['supplier_name'],'Example')
                self.assertEqual(metadata['task_id'],task)
                event['level']='high';save()
                self.assertEqual(m.record(db,file)['new_alerts'],1)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM events').fetchone()[0],2)
                m.start(db,True)
                with self.assertRaises(ValueError): m.record(db,file)
                m.export(db,Path(tmp)/'export')
                self.assertTrue((Path(tmp)/'export/checks.csv').exists())
            finally:
                db.close()

    def test_evidence_and_identity(self):
        result={'identity_status':'confirmed','identity_basis':'test','events':[],
                'coverage':{c:{'status':'checked','sources':[],'note':'test'} for c in m.CATEGORIES}}
        with self.assertRaises(ValueError): m.validate_result(result)


if __name__ == '__main__':
    unittest.main()
