import unittest

from finetune.staged_v9 import detect_spans, parse_simple_span, run


def ratio(value=2, op='ge'):
    return {'type': 'financial_ratio', 'scope': 'company', 'mandatory': 'mandatory',
            'expression': {'op': op, 'field': 'current_ratio', 'value': value}}


class StagedTests(unittest.TestCase):
    def test_single_explicit_correction_and_roundtrip(self):
        text = 'Bidders must have a current ratio of no less than 1.2.'
        result = run(text, ratio(), [text])
        self.assertEqual(result['action'], 'source_corrected')
        self.assertEqual(result['v1'], ratio(1.2))
        self.assertEqual(result['spans'][0]['text'], text)

    def test_source_only_and_completion(self):
        text = 'Bidders must have a current ratio of at least 1.2.'
        self.assertEqual(run(text)['v1'], ratio(1.2))
        empty = dict(ratio(), expression=None)
        self.assertEqual(run(text, empty)['action'], 'source_completed')

    def test_complex_logic_and_qualifiers_preserved(self):
        target = ratio()
        target['expression'] = {'op': 'or', 'args': [ratio(1)['expression'], ratio(2)['expression']]}
        result = run('Bidders must have a current ratio of at least 1 or at least 2.', target)
        self.assertEqual(result['v1'], target)
        self.assertEqual(result['criteria'][0]['logic'], ['or'])
        self.assertFalse(result['source_parses'])

    def test_exceptions_and_untrusted_spans(self):
        text = 'Bidders must have a current ratio of at least 2 unless exempt.'
        spans = detect_spans(text, ['invented requirement'])
        self.assertTrue(spans[0]['exception_cues'])
        self.assertIsNone(parse_simple_span(spans[0]))
        self.assertEqual(run(text, ratio(), ['invented requirement'])['v1'], ratio())


if __name__ == '__main__':
    unittest.main()
