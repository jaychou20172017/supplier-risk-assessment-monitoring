import copy
import tempfile
import unittest
from pathlib import Path
from openpyxl import load_workbook
from build_report_workbook import build, LABELS


class ReportTests(unittest.TestCase):
    def sample(self):
        return {
            'supplier_id': '00001', 'supplier_name': '=1+1',
            'identity_status': 'uncertain', 'identity_basis': '名称不足以核实',
            'coverage': {k: {'status': 'unavailable', 'note': '未完成检索', 'sources': []} for k in LABELS},
            'events': [{'category': 'news', 'level': 'high', 'verification': 'pending', 'event_date': 'unknown',
                        'summary': '=HYPERLINK("https://example.org","线索")', 'reason': '待核实',
                        'recommendation': '核对主体', 'url': 'https://example.org'}],
        }

    def test_1000_suppliers_all_rows_and_text_preserved(self):
        records = []
        for index in range(1000):
            record = copy.deepcopy(self.sample())
            record['supplier_id'] = str(index).zfill(5)
            records.append(record)
        with tempfile.TemporaryDirectory() as directory:
            try:
                build(records, directory)
            except ValueError as exc:
                if '未找到中文字体' in str(exc):
                    self.skipTest('本机缺少报告预览中文字体')
                raise
            wb = load_workbook(Path(directory) / '监控摘要表格.xlsx')
            self.assertEqual(wb['供应商结果'].max_row, 1001)
            self.assertEqual(wb['预警明细'].max_row, 1001)
            self.assertEqual(wb['检查覆盖'].max_row, 6001)
            self.assertEqual(wb['监控摘要']['B2'].value, 1000)
            self.assertEqual(wb['监控摘要']['B6'].value, 1000)
            self.assertEqual(wb['供应商结果']['A2'].value, '00000')
            self.assertEqual(wb['供应商结果']['B2'].value, '=1+1')
            self.assertEqual(wb['供应商结果']['B2'].data_type, 's')
            self.assertEqual(wb['预警明细']['G2'].data_type, 's')
            self.assertTrue((Path(directory) / '监控摘要.png').is_file())
            wb.close()

    def test_duplicate_supplier_rejected_before_output(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, '重复供应商编号'):
                build([self.sample(), self.sample()], directory)
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
