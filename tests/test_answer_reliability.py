import unittest

from core.generation.answer import (generate_answer, relevant_passages, selection_passages,
                                    select_source_answer, validate_evidence)


class AnswerReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.names = {'one': 'Tender_one', 'two': 'Tender_two'}
        self.hits = [
            {'document_id': 'two', 'page': 8,
             'context': 'The contract notice describes the tender procedure.'},
            {'document_id': 'one', 'page': 17,
             'context': 'Average yearly turnover of the last two financial years above EUR 650,000, '
                        'or annual turnover of the latest financial year above EUR 650,000.'}]
        self.question = 'What minimum turnover is required?'

    def test_passage_keeps_alternatives_and_provenance(self):
        passages = relevant_passages(self.question, self.hits, self.names)
        self.assertEqual((passages[0]['document'], passages[0]['page']), ('Tender_one', 17))
        self.assertIn('or annual turnover', passages[0]['text'])

    def test_missing_periods_and_alternative_flagged(self):
        parsed = {'answer': 'Turnover must exceed EUR 650,000.',
                  'citations': [('Tender_one', 17)]}
        self.assertEqual(validate_evidence(parsed, self.question, self.hits, self.names)[-1],
                         'missing_conditions')
        parsed['answer'] = ('Average yearly turnover of the last two financial years above EUR 650,000, '
                            'or annual turnover of the latest financial year above EUR 650,000.')
        self.assertIsNone(validate_evidence(parsed, self.question, self.hits, self.names)[-1])

    def test_valid_page_from_other_document_is_not_criterion_support(self):
        parsed = {'answer': 'The contract notice describes the tender procedure.',
                  'citations': [('Tender_two', 8)]}
        self.assertEqual(validate_evidence(parsed, self.question, self.hits, self.names)[-1],
                         'criterion_citation')

    def test_no_passage_for_unrelated_award_question(self):
        self.assertEqual(relevant_passages('Which company won the contract?', self.hits, self.names), [])

    def test_fabricated_claim_cannot_be_supported_by_page_membership(self):
        hits = [{'document_id': 'one', 'page': 10,
                 'context': 'The platform shall support peer review.'}]
        parsed = {'answer': 'The platform uses a dedicated server owned by EuroHPC.',
                  'citations': [('Tender_one', 10)]}
        self.assertIsNotNone(validate_evidence(parsed, 'Where is the platform hosted?', hits, self.names)[-1])

    def test_procedure_id_digits_are_not_claim_quantities(self):
        hits = [{'document_id': 'one', 'page': 52,
                 'procedure_id': 'OP/2024/OP/0024',
                 'context': 'Patches must be delivered within 30 days of release.'}]
        parsed = {'answer': 'Patches must be delivered within 30 days of release under EC-OP/2024/OP/0024.',
                  'citations': [('Tender_one', 52)]}
        self.assertIsNone(validate_evidence(parsed, 'When must patches be delivered?', hits, self.names)[-1])

    def test_label_selection_returns_only_verbatim_source(self):
        class Selector:
            def chat(self, messages, adapter, max_new_tokens):
                self.limit = max_new_tokens
                return 'A'

        model = Selector()
        hits = [{'document_id': 'one', 'page': 17,
                 'context': 'Turnover must exceed EUR 650,000 over two years, or the latest year.'}]
        from unittest.mock import patch
        with patch('core.generation.answer.document_names', return_value=self.names):
            result = generate_answer(model, 'What turnover is required?', hits)
        self.assertEqual(result['answer'], hits[0]['context'])
        self.assertEqual(result['valid_citations'], [('Tender_one', 17)])
        self.assertLessEqual(model.limit, 12)

    def test_no_selection_for_unrelated_question(self):
        self.assertEqual(selection_passages('Which company won the contract?', self.hits, self.names), [])

    def test_no_override_of_abstention_or_invalid_label(self):
        class Selector:
            def __init__(self, reply):
                self.reply = reply

            def chat(self, *args, **kwargs):
                return self.reply

        passages = [{'document': 'Tender_one', 'page': 17, 'text': 'A requirement.', 'score': 1.2}]
        for reply in ('N', 'NONE', 'C', 'A because it matches'):
            self.assertIsNone(select_source_answer(Selector(reply), self.question, passages)[1])
        self.assertEqual(select_source_answer(Selector('A'), self.question, passages)[1], passages[0])

    def test_criterion_block_retains_its_list(self):
        hits = [{'document_id': 'one', 'page': 7,
                 'context': 'Criterion T1 The project must meet these conditions: '
                            '• Duration of at least two years; • Client active in 2 countries; '
                            '• Over 500 staff. Basis for assessment The tenderer is assessed.'}]
        passages = selection_passages('What must the T1 project look like?', hits, self.names)
        self.assertIn('Over 500 staff', passages[0]['text'])
        self.assertNotIn('Basis for assessment', passages[0]['text'])


if __name__ == '__main__':
    unittest.main()
