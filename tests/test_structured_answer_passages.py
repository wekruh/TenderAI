import unittest

from core.generation.answer import _structured_passages, expand_selected_passage


class StructuredPassageTests(unittest.TestCase):
    def passages(self, question, text):
        return _structured_passages(question, [{'document_id': 'doc', 'page': 2, 'context': text}])

    def test_list_retains_lots_and_period(self):
        passages = self.passages(
            'How does the minimum yearly turnover differ between lots?',
            'The Tenderer must have a minimum yearly turnover of: • EUR 100 for Lot 1, '
            '• EUR 200 for Lot 2, in the last three years. To evidence compliance with this '
            'criterion, submit accounts.')
        self.assertTrue(passages)
        self.assertIn('Lot 2', passages[0][2])
        self.assertIn('last three years', passages[0][2])
        self.assertNotIn('submit accounts', passages[0][2])

    def test_explicit_request_retains_alternatives(self):
        passages = self.passages(
            'How can tenderers demonstrate legal capacity?',
            'Legal capacity Requirement The tenderers are asked to prove legal capacity '
            'by a register entry or sworn declaration. Evidence required for other matters.')
        self.assertTrue(passages)
        self.assertIn('or sworn declaration', passages[0][2])

    def test_numbered_criterion_stops_at_next(self):
        passages = self.passages(
            'What stakeholder engagement experience is required?',
            '2.3 The tenderer shall demonstrate stakeholder engagement experience in the last '
            'five years. 2.4 The tenderer shall provide financial statements.')
        self.assertTrue(passages)
        self.assertNotIn('2.4', passages[0][2])

    def test_unrelated_and_optional_text_not_promoted(self):
        self.assertFalse(self.passages(
            'What stakeholder engagement experience is required?',
            '2.3 The tenderer may provide stakeholder engagement experience. '
            '2.4 The tenderer shall provide financial statements.'))

    def test_elaboration_keeps_section_reference_and_abbreviation(self):
        hit = {'document_id': 'doc', 'page': 2, 'context':
               'Experience is required. More specifically, services in Section 3.1 '
               '(i.e. administrative services) must cover five years. To evidence compliance, submit a list.'}
        selected = {'document': 'Example', 'page': 2, 'text': 'Experience is required.'}
        expanded = expand_selected_passage('What experience is required?', selected, [hit], {'doc': 'Example'})
        self.assertIn('five years.', expanded['text'])
        self.assertNotIn('submit a list', expanded['text'])


if __name__ == '__main__':
    unittest.main()
