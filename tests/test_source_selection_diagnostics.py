import unittest

from core.generation.answer import expand_selected_passage, selection_passages


class SourceSelectionDiagnosticTests(unittest.TestCase):
    names = {'doc': 'Example'}

    def select(self, question, text):
        return selection_passages(question, [{'document_id': 'doc', 'page': 3, 'context': text}], self.names)

    def test_table_deadline_without_directive(self):
        passages = self.select('When is the application deadline?',
                               'Application deadline 14/05/2027 at 12:00\nReview starts 16/05/2027')
        self.assertTrue(passages)
        self.assertIn('14/05/2027', passages[0]['text'])

    def test_definition_with_quantity(self):
        passages = self.select('How many hours constitute a service day?',
                               'A service day is considered to be 8 hours of work.')
        self.assertTrue(passages)
        self.assertIn('8 hours', passages[0]['text'])

    def test_table_dates_keep_their_own_labels(self):
        passages = self.select('When is the closing date for offers?',
                               'Clarification deadline 12/05/2027 at 12:00\n'
                               'Closing date for offers 20/05/2027 at 14:00')
        self.assertTrue(passages)
        self.assertIn('20/05/2027', passages[0]['text'])
        self.assertNotIn('12/05/2027', passages[0]['text'])

    def test_referential_quote_keeps_its_subject(self):
        hit = {'document_id': 'doc', 'page': 3, 'context':
               'The Operations Manager will have a key role. Support provided by this role '
               'must be ensured throughout the contract.'}
        selected = {'document': 'Example', 'page': 3,
                    'text': 'Support provided by this role must be ensured throughout the contract.'}
        expanded = expand_selected_passage('What role provides support?', selected, [hit], self.names)
        self.assertIn('Operations Manager', expanded['text'])

    def test_negative_statement_can_answer_yes_no(self):
        passages = self.select('Is the fixed price negotiable?',
                               'The fixed price is not negotiable.')
        self.assertTrue(passages)
        self.assertIn('not negotiable', passages[0]['text'])

    def test_unrelated_number_cannot_answer_quantity(self):
        passages = self.select('How many years of professional experience must a project manager have?',
                               'The company must submit its annual turnover within 3 years.')
        self.assertEqual(passages, [])

    def test_date_and_time_requires_both(self):
        self.assertEqual(self.select('What is the closing date and time for offers?',
                                     'Closing date and time for offers 20/05/2027'), [])
        passages = self.select('What is the closing date and time for offers?',
                               'Closing date and time for offers 20/05/2027 at 14:00')
        self.assertTrue(passages)
        self.assertIn('14:00', passages[0]['text'])

    def test_mandatory_condition_cannot_be_answered_by_permission(self):
        self.assertEqual(self.select('What mandatory condition applies to data protection?',
                                     'The data protection register may be shared with the supervisor.'), [])

    def test_each_does_not_accept_one_conditional_case(self):
        self.assertEqual(self.select('What must the contractor do for each release?',
                                     'If the release is mandatory, the contractor must provide a plan.'), [])
        self.assertEqual(self.select('What must the contractor do for each release?',
                                     'The contractor must provide technical expertise to third parties.'), [])

    def test_unresolved_role_does_not_identify_a_person(self):
        self.assertEqual(self.select('What role provides support throughout the contract?',
                                     'Support provided by this role must continue throughout the contract.'), [])

    def test_unstated_winner_and_mismatched_code_remain_unknown(self):
        self.assertEqual(self.select('Which company won the contract?',
                                     'The company must submit a tender for the contract.'), [])
        self.assertEqual(self.select('What is required under criterion T2?',
                                     'T1 The tenderer must provide three references.'), [])


if __name__ == '__main__':
    unittest.main()
