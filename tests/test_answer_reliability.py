import unittest
from unittest.mock import Mock, patch

from core.generation.answer import (expand_selected_passage, generate_answer, relevant_passages, selection_passages,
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
        with patch('core.generation.answer.document_names', return_value=self.names):
            result = generate_answer(model, 'What turnover is required?', hits)
        self.assertEqual(result['answer'], hits[0]['context'])
        self.assertEqual(result['valid_citations'], [('Tender_one', 17)])
        self.assertLessEqual(model.limit, 12)

    def test_no_selection_for_unrelated_question(self):
        self.assertEqual(selection_passages('Which company won the contract?', self.hits, self.names), [])

    def test_annual_and_yearly_match_in_both_directions(self):
        for query, source in [('annual', 'yearly'), ('yearly', 'annual')]:
            with self.subTest(query=query):
                text = f'The tenderer must have a minimum {source} turnover of EUR 750,000.'
                hits = [{'document_id': 'one', 'page': 8, 'context': text}]
                passages = selection_passages(f'What is the minimum {query} turnover required?', hits, self.names)
                self.assertEqual(passages[0]['text'], text)

    def test_yearly_turnover_does_not_establish_annual_profit(self):
        hits = [{'document_id': 'one', 'page': 8,
                 'context': 'The tenderer must have a minimum yearly turnover of EUR 750,000.'}]
        question = 'What is the minimum annual profit required?'
        self.assertEqual(selection_passages(question, hits, self.names), [])
        with patch('core.generation.answer.document_names', return_value=self.names):
            result = generate_answer(Mock(model=object()), question, hits)
        self.assertTrue(result['insufficient'])
        self.assertEqual(result['answer_mode'], 'abstained')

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

    def test_explicit_criterion_code_excludes_other_headings(self):
        hits = [{'document_id': 'one', 'page': 7, 'context':
                 'CF5 Mandatory Platform shall be hosted in a European cloud domain.'},
                {'document_id': 'one', 'page': 9, 'context':
                 'SV1 Mandatory Hosting of the platform must be in two EU cloud zones.'}]
        passages = selection_passages('Where must the platform be hosted under SV1?', hits, self.names)
        self.assertTrue(passages)
        self.assertTrue(all(p['page'] == 9 for p in passages))

    def test_missing_comparison_procedure_cannot_be_filled_by_another(self):
        class Selector:
            def chat(self, *args, **kwargs):
                return 'A'

        hits = [{'document_id': 'one', 'page': 7, 'procedure_id': 'AAA/2026/OP/0001',
                 'context': 'Annual turnover must exceed EUR 100,000.'}]
        with patch('core.generation.answer.document_names', return_value=self.names):
            result = generate_answer(Selector(), 'Compare turnover of AAA/2026/OP/0001 and BBB/2026/OP/0002', hits)
        self.assertTrue(result['insufficient'])
        self.assertEqual(result['valid_citations'], [])

    def test_different_labelled_passages_are_exposed_for_review(self):
        class Selector:
            def chat(self, *args, **kwargs):
                return 'A'

        hits = [
            {'document_id': 'one', 'page': 7,
             'context': 'T5 The tenderer must have certification or equivalent.'},
            {'document_id': 'one', 'page': 8,
             'context': 'T5 The tenderer must have certification.'}]
        with patch('core.generation.answer.document_names', return_value=self.names):
            result = generate_answer(Selector(), 'What certification is required?', hits)
        self.assertEqual({p for _, p in result['valid_citations']}, {7, 8})
        self.assertIn('Verify version', result['uncertainty'])

    def test_list_introduction_and_condition_stay_with_requirement(self):
        text = ('The contractor must notify the authority. The contractor shall provide the following information: '
                '\uf0b7 Purpose of the change. \uf0b7 Risks and mitigation. Only if the authority agrees may work begin. '
                'The authority reserves other rights.')
        hit = {'document_id': 'one', 'page': 7, 'context': text}
        selected = {'document': 'Tender_one', 'page': 7, 'text': 'The contractor must notify the authority.'}
        result = expand_selected_passage('What must the contractor do?', selected, [hit], self.names)
        self.assertIn('Risks and mitigation', result['text'])
        self.assertIn('Only if the authority agrees', result['text'])
        self.assertNotIn('reserves other rights', result['text'])

    def test_definition_does_not_match_a_noun_in_a_heading(self):
        hit = {'document_id': 'one', 'page': 7,
               'context': 'Time and means orders. A person-day is considered to be 8 hours work.'}
        passages = selection_passages('What is the length of a person-day for time-and-means orders?',
                                      [hit], self.names)
        self.assertIn('8 hours', passages[0]['text'])

    def test_broad_criterion_keeps_technical_qualifiers(self):
        hit = {'document_id': 'one', 'page': 7, 'context':
               'T6 The tenderer must provide a reference to exactly two projects. '
               'The references shall include experience with a relational database. '
               'The references shall include experience with three-tier architecture. '
               'The Tenderer, including its team, is assessed together.'}
        passages = selection_passages('How many project references are required and under which conditions?',
                                      [hit], self.names)
        self.assertIn('relational database', passages[0]['text'])
        self.assertIn('three-tier architecture', passages[0]['text'])


if __name__ == '__main__':
    unittest.main()
