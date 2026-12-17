import unittest

from core.retrieval.focused import criterion_codes, focused_candidates, focused_context, page_tokens, scoped_query


class FocusedRetrievalTests(unittest.TestCase):
    def test_scoped_query_removes_only_known_identifiers(self):
        question = 'Compare T1 for ABC/2025/OP/001 and XYZ/2026/OP/002.'
        self.assertEqual(scoped_query(question, ['abc/2025/op/001', 'XYZ/2026/OP/002']),
                         'Compare T1 for and .')
        self.assertEqual(scoped_query(question, None), question)
        self.assertEqual(scoped_query(question, []), question)
        self.assertEqual(question, 'Compare T1 for ABC/2025/OP/001 and XYZ/2026/OP/002.')

    def test_scoped_query_preserves_longer_and_unrelated_identifiers(self):
        question = 'What is required by P10, P1-REV, X.P1 and P1.2 under P1?'
        cleaned = scoped_query(question, ['P1'])
        for identifier in ('P10', 'P1-REV', 'X.P1', 'P1.2'):
            self.assertIn(identifier, cleaned)
        self.assertNotIn('under P1', cleaned)

    def test_scoped_query_keeps_identifier_only_questions(self):
        for question in ('P1', 'What is P1?', 'Compare P1 and P2'):
            self.assertEqual(scoped_query(question, ['P1', 'P2']), question)

    def test_pdf_line_break_and_codes(self):
        self.assertEqual(page_tokens('develop-\nment T1'), ['development', 't1'])
        self.assertEqual(criterion_codes('BUDG/2026/OP/0013 criterion T1 and F2'), {'t1', 'f2'})

    def test_only_scoped_rows_can_be_returned(self):
        rows = [{'document_id': 'a', 'page': 1}, {'document_id': 'a', 'page': 2}]
        pages = {('a', 1): 'T3 project references', ('a', 2): 'T1 project duration',
                 ('other', 1): 'T1 project duration'}
        result = focused_candidates(rows, pages, rows[:1], 'T1 project duration')
        self.assertEqual(result[0]['page'], 2)
        self.assertTrue(all(r['document_id'] == 'a' for r in result))

    def test_context_keeps_late_criterion(self):
        text = 'unrelated background ' * 300 + 'T1 required project duration is two years.'
        context = focused_context(text, 'T1 required project duration')
        self.assertIn('T1 required project duration', context[:1500])
        self.assertLessEqual(len(context), 3500)


if __name__ == '__main__':
    unittest.main()
