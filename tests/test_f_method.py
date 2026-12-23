import json
import unittest

from core.extraction.f_method import run_two_stage


class FMethodTests(unittest.TestCase):
    def test_verified_spans_only_and_full_source_retained(self):
        calls = []
        target = {'type': 'other', 'scope': 'unknown', 'mandatory': 'unclear', 'expression': None}

        def generate(messages, budget, constrained):
            calls.append((messages, budget, constrained))
            return '["must apply", "invented"]' if len(calls) == 1 else json.dumps(target)

        raw, parsed, errors, spans = run_two_stage('Applicants must apply.', generate)
        self.assertEqual(spans, ['must apply'])
        self.assertEqual(parsed, target)
        self.assertFalse(errors)
        self.assertIn('Applicants must apply.', calls[1][0][-1]['content'])
        self.assertEqual([(c[1], c[2]) for c in calls], [(160, False), (320, True)])

    def test_extra_text_is_an_error(self):
        outputs = iter(['[]', 'comment {"type":"other","scope":"unknown","mandatory":"unclear","expression":null}'])
        _, _, errors, _ = run_two_stage('No condition', lambda *args: next(outputs))
        self.assertTrue(errors)


if __name__ == '__main__':
    unittest.main()
