import unittest
from compare_feishu_sync import compare


class CompareTests(unittest.TestCase):
    def test_url_label_may_change_but_target_must_match(self):
        local = [{'fields': {'编号': '1', '网址': {'text': '来源', 'link': 'https://example.com'}}}]
        remote = [{'record_id': 'a', 'fields': {'编号': '1', '网址': {'text': 'https://example.com', 'link': 'https://example.com'}}}]
        self.assertEqual(compare(local, remote, '编号')['counts']['unchanged'], 1)
        remote[0]['fields']['网址']['link'] = 'https://example.org'
        self.assertEqual(compare(local, remote, '编号')['counts']['update'], 1)
    def test_omitted_empty_text_matches(self):
        result = compare([{'fields': {'编号': '1', '别名': ''}}], [{'record_id': 'a', 'fields': {'编号': '1'}}], '编号')
        self.assertEqual(result['counts']['unchanged'], 1)

    def test_false_and_zero_do_not_match_missing(self):
        for value in (False, 0):
            result = compare([{'fields': {'编号': '1', '值': value}}], [{'record_id': 'a', 'fields': {'编号': '1'}}], '编号')
            self.assertEqual(result['counts']['update'], 1)

    def test_actions_and_manual_fields(self):
        local = [{'fields': {'编号': '1', '摘要': '原文'}}, {'fields': {'编号': '2', '摘要': '新文'}}, {'fields': {'编号': '3'}}]
        remote = [{'record_id': 'a', 'fields': {'编号': [{'text': '1'}], '摘要': [{'text': '原文'}], '处理备注': '人工'}}, {'record_id': 'b', 'fields': {'编号': '2', '摘要': '旧文'}}, {'record_id': 'c', 'fields': {'编号': '4'}}]
        result = compare(local, remote, '编号')
        self.assertEqual(result['counts'], {'create': 1, 'update': 1, 'unchanged': 1})
        self.assertEqual(result['items'][1]['fields'], {'摘要': '新文'})
        self.assertEqual(result['remote_only_count'], 1)

    def test_duplicate_stops(self):
        with self.assertRaises(ValueError):
            compare([], [{'fields': {'编号': '1'}}, {'fields': {'编号': '1'}}], '编号')

    def test_empty_rows_ignored_without_deletion(self):
        result = compare([{'fields': {'编号': '1'}}], [{'fields': {}}, {'fields': {'编号': []}}, {'fields': {'编号': [{'text': ''}]}}], '编号')
        self.assertEqual(result['ignored_blank_records'], 3)
        self.assertEqual(result['counts']['create'], 1)

    def test_partial_rows_and_meaningful_values_stop(self):
        for value in ('有内容', 0, False):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compare([], [{'record_id': 'rec1', 'fields': {'编号': '', '其他': value}}], '编号')


if __name__ == '__main__':
    unittest.main()
