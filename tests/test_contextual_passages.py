import unittest

from core.generation.answer import _answer_shape, selection_passages


class ContextualPassageTests(unittest.TestCase):
    def select(self, question, text):
        return selection_passages(question, [{'document_id': 'doc', 'page': 2, 'context': text}],
                                  {'doc': 'Example'})

    def test_labelled_envelope_uses_its_contents(self):
        results = self.select('Which documents belong in Envelope C?',
                              'Envelope A – Administrative documents.\n'
                              'Envelope C – Financial proposal. One signed original is required.')
        self.assertTrue(results)
        self.assertIn('Envelope C', results[0]['text'])

    def test_for_how_long_keeps_duration(self):
        results = self.select('For how long must exclusion criteria be fulfilled?',
                              'Tenderers must continue to fulfil the exclusion criteria throughout '
                              'the procedure and the contract.')
        self.assertTrue(results)
        self.assertIn('throughout', results[0]['text'])

    def test_wrong_score_type_and_incomplete_quote_rejected(self):
        self.assertFalse(_answer_shape('What technical score is required?',
                                       'The financial score is 70 points.'))
        self.assertFalse(_answer_shape('Which letter of intent is required?',
                                       'Submit a subcontractor letter or a non-subcontractor'))

    def test_liability_of_other_party_is_not_group_liability(self):
        self.assertFalse(_answer_shape('What liability do group members have?',
                                       'The authority accepts no liability for the tender.'))

    def test_optional_and_mandatory_both_present(self):
        self.assertFalse(_answer_shape('How do optional items affect mandatory costs?',
                                       'Optional items are priced separately.'))


if __name__ == '__main__':
    unittest.main()
