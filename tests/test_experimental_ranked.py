import unittest
from unittest.mock import patch

from core.generation.experimental_ranked import generate_d, ranked_candidates


class RankedTests(unittest.TestCase):
    names = {'d': 'Document'}
    hits = [{'document_id': 'd', 'page': 4, 'procedure_id': 'P', 'context':
             'The tender is submitted in PDF. The deadline is 30 days after notice. '
             'The contractor must sign the delivery safety plan.'}]
    empty = {'insufficient': True, 'unsupported': True, 'valid_citations': [], 'source_excerpts': []}

    def test_ranked_spans_are_source_bound_and_deterministic(self):
        rows = ranked_candidates('What delivery safety plan must the contractor sign?', self.hits, self.names)
        self.assertTrue(rows)
        self.assertIn('safety plan', rows[0]['text'])
        self.assertEqual(rows, ranked_candidates('What delivery safety plan must the contractor sign?', self.hits, self.names))
        for row in rows:
            self.assertIn(row['text'], self.hits[0]['context'])
            self.assertEqual((row['document'], row['page']), ('Document', 4))

    def test_no_evidence_and_comparison_preserve_c(self):
        self.assertIs(generate_d(None, 'Compare P and Q', self.hits, self.empty, self.names), self.empty)
        self.assertIs(generate_d(None, 'What is required?', [], self.empty, self.names), self.empty)

    @patch('core.generation.experimental_ranked.select_source_answer')
    def test_selection_returns_verbatim_attribution(self, select):
        select.side_effect = lambda model, q, rows: ('A', rows[0])
        result = generate_d(None, 'What delivery safety plan must the contractor sign?',
                            self.hits, self.empty, self.names)
        self.assertEqual(result['answer_mode'], 'experimental_ranked_selection')
        self.assertEqual(result['valid_citations'], [('Document', 4)])
        self.assertIn(result['answer'], self.hits[0]['context'])

    @patch('core.generation.experimental_ranked.select_source_answer', return_value=('N', None))
    def test_abstention_preserves_accepted_c(self, select):
        original = {'insufficient': False, 'unsupported': False, 'valid_citations': [('Document', 4)],
                    'source_excerpts': [{'document': 'Document', 'page': 4,
                                         'text': 'The contractor must sign the delivery safety plan.'}]}
        self.assertIs(generate_d(None, 'What delivery safety plan must the contractor sign?',
                                 self.hits, original, self.names), original)
        self.assertIn(original['source_excerpts'][0]['text'], [x['text'] for x in select.call_args.args[2]])

    @patch('core.generation.experimental_ranked.select_source_answer', side_effect=RuntimeError('failed'))
    def test_failure_abstains_without_c(self, select):
        result = generate_d(None, 'What delivery safety plan must the contractor sign?',
                            self.hits, self.empty, self.names)
        self.assertTrue(result['insufficient'])

    def test_multi_source_c_preserved(self):
        original = {'insufficient': False, 'unsupported': False, 'valid_citations': [('Document', 4)],
                    'source_excerpts': [{}, {}]}
        self.assertIs(generate_d(None, 'What is required?', self.hits, original, self.names), original)
