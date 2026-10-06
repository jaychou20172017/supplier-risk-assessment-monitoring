import unittest
from pull_feishu_suppliers import supplier_rows


class PullTests(unittest.TestCase):
    table = {'key': '编号', 'fields': {'supplier_id': '编号', 'name': '名称', 'country': '国家', 'enabled': '启用'}, 'boolean_options': {'yes': '是', 'no': '否'}}

    def record(self):
        return {'record_id': 'a', 'fields': {'编号': [{'text': '00001'}], '名称': '=来源文本', '国家': 'CN', '启用': '否'}}

    def test_text_ids_disabled_and_blank_rows(self):
        result = supplier_rows([self.record(), {'record_id': 'b', 'fields': {}}], self.table)
        self.assertEqual(result, [['00001', '=来源文本', 'CN', 'no']])

    def test_duplicate_or_unknown_option_stops(self):
        with self.assertRaises(ValueError):
            supplier_rows([self.record(), self.record()], self.table)
        record = self.record()
        record['fields']['启用'] = ''
        with self.assertRaises(ValueError):
            supplier_rows([record], self.table)


if __name__ == '__main__':
    unittest.main()
