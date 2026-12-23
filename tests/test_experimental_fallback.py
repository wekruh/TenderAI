import unittest

from core.generation.experimental_fallback import generate_c_plus, source_windows


class Selector:
    def __init__(self, answer='A'):
        self.answer = answer

    def chat(self, *args, **kwargs):
        return self.answer


class FallbackTests(unittest.TestCase):
    names = {'id': 'Document'}
    empty = {'insufficient': True, 'unsupported': True, 'valid_citations': []}

    def test_numbered_clause_and_table_row_are_attributable(self):
        hits = [{'document_id': 'id', 'page': 4, 'context':
                 '2.1.3 M The risk register shall contain identified risks and mitigation methods\n'
                 '2.1.4 M The schedule shall contain dates'}]
        rows = source_windows('What must the risk register contain?', hits, self.names)
        self.assertTrue(rows)
        self.assertEqual(rows[0]['page'], 4)
        self.assertIn('mitigation methods', rows[0]['text'])
        self.assertNotIn('schedule', rows[0]['text'])

        hits[0]['context'] = 'Scale Score %\nGood 60-70\nVery Good 71-85\nExcellent 86-95'
        rows = source_windows('What percentage range is labelled Very Good?', hits, self.names)
        self.assertTrue(rows)
        self.assertIn('Very Good 71-85', rows[0]['text'])

    def test_preserves_existing_c_without_calling_model(self):
        a = {'answer': 'Existing', 'insufficient': False, 'unsupported': False,
             'valid_citations': [('Document', 1)]}
        result = generate_c_plus(Selector('N'), 'Question', [], a, self.empty, self.names)
        self.assertEqual(result['answer'], 'Existing')
        self.assertEqual(result['combination_mode'], 'a')

    def test_fallback_uses_only_selected_source(self):
        hits = [{'document_id': 'id', 'page': 4,
                 'context': 'The risk register shall contain identified risks and mitigation methods.'}]
        result = generate_c_plus(Selector(), 'What must the risk register contain?',
                                 hits, self.empty, self.empty, self.names)
        self.assertFalse(result['unsupported'])
        self.assertEqual(result['valid_citations'], [('Document', 4)])
        self.assertIn(result['answer'], hits[0]['context'])
        self.assertTrue(generate_c_plus(Selector('N'), 'What must the risk register contain?',
                                        hits, self.empty, self.empty, self.names)['unsupported'])

    def test_unrelated_evidence_abstains(self):
        hits = [{'document_id': 'id', 'page': 1, 'context': 'The office opens on Monday.'}]
        self.assertFalse(source_windows('What is the financial turnover threshold?', hits, self.names))

    def test_model_failure_abstains(self):
        class Broken:
            def chat(self, *args, **kwargs):
                raise RuntimeError('failed')

        hits = [{'document_id': 'id', 'page': 4,
                 'context': 'The risk register shall contain identified risks and mitigation methods.'}]
        result = generate_c_plus(Broken(), 'What must the risk register contain?',
                                 hits, self.empty, self.empty, self.names)
        self.assertTrue(result['unsupported'])


if __name__ == '__main__':
    unittest.main()
