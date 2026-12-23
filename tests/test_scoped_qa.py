import sqlite3
import unittest
from unittest.mock import patch

from core.generation.scoped_qa import (answer_comparison, comparison_passages, comparison_queries,
                                       named_comparison_procedures)


class ScopedQATests(unittest.TestCase):
    def test_comparison_only_for_explicit_procedures(self):
        self.assertEqual(comparison_queries('What is turnover?', ['A', 'B']), [])
        self.assertEqual(comparison_queries('Compare turnover of A and B', ['A', 'C']), [])
        self.assertEqual(comparison_queries('Compare the turnover requirements of A and B', ['A', 'B']),
                         [('A', 'What are the turnover requirements for A?'),
                          ('B', 'What are the turnover requirements for B?')])

    def test_named_procedures_follow_question_order_and_exact_boundaries(self):
        question = 'Compare turnover of BBB/2026/OP/0002 and AAA/2026/OP/0001'
        available = ['AAA/2026/OP/0001', 'BBB/2026/OP/0002', 'AAA/2026/OP/000']
        self.assertEqual(named_comparison_procedures(question, available),
                         ['BBB/2026/OP/0002', 'AAA/2026/OP/0001'])

    def test_passages_preserve_procedure_and_page(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            create table documents(id text, procedure_id text);
            create table pages(document_id text, page integer, text text);
            insert into documents values ('doc-a','A'), ('doc-b','B');
            insert into pages values ('doc-a',7,'Annual turnover above EUR 100,000.'),
                                     ('doc-b',9,'Annual turnover above EUR 900,000.');
        """)
        search = type('SearchStub', (), {'db': db})()
        hits = comparison_passages(search, 'A', 'What is annual turnover for A?')
        self.assertEqual([(h['document_id'], h['page']) for h in hits], [('doc-a', 7)])
        self.assertEqual(comparison_passages(search, 'missing', 'turnover'), [])

    def test_fallback_keeps_source_and_flags_review(self):
        class Model:
            def chat(self, messages, adapter, max_new_tokens):
                if adapter:
                    return '{"answer":"Insufficient evidence","citations":[],"uncertainty":""}'
                return '{"answer":"Annual turnover exceeds EUR 100.","citations":[{"document":"doc","page":7}],"uncertainty":""}'

        hit = {'document_id': 'hash', 'page': 7, 'context': 'Annual turnover exceeds EUR 100.'}
        with patch('core.generation.scoped_qa.comparison_passages', return_value=[hit]):
            parts = answer_comparison(Model(), object(), 'Compare turnover of A and B',
                                      ['A', 'B'], {'hash': 'doc'})
        self.assertEqual(len(parts), 2)
        self.assertTrue(all(p['answer_mode'] == 'base_fallback' and p['review_required'] for p in parts))
        self.assertEqual(parts[0]['source_excerpts'][0]['page'], 7)


if __name__ == '__main__':
    unittest.main()
