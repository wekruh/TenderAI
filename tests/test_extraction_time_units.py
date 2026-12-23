import json
import pathlib
import unittest

from core.extraction.model_extractor import assess_extracted, comparison_warnings


def time_leaf(field, value):
    return {'op': 'le', 'field': field, 'value': value}


class TimeUnitTests(unittest.TestCase):
    def test_working_days_cannot_be_reported_as_hours(self):
        text = 'The contractor must return the signed form within 5 working days.'
        expression = time_leaf('response_time_hours', 5)
        warnings = comparison_warnings(expression, text)
        self.assertTrue(any('5 working days' in warning for warning in warnings))
        parsed = {'type': 'other', 'scope': 'contract', 'mandatory': 'mandatory',
                  'expression': expression}
        result = assess_extracted(parsed, {'response_time_hours': {'value': 1}},
                                  {'original_text': text})
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['reason'], 'source comparison mismatch')
        self.assertNotIn('preview_status', result)

    def test_mixed_units_do_not_invalidate_correct_hours(self):
        text = 'The provider must respond within 4 hours and resolve the incident within 5 days.'
        correct_hours = time_leaf('response_time_hours', 4)
        self.assertEqual(comparison_warnings(correct_hours, text), [])
        mixed = {'op': 'and', 'args': [correct_hours, time_leaf('resolution_time_hours', 5)]}
        warnings = comparison_warnings(mixed, text)
        self.assertEqual(len(warnings), 1)
        self.assertIn('resolution_time_hours', warnings[0])
        self.assertIn('5 days', warnings[0])

    def test_equal_numbers_in_different_units_remain_ambiguous(self):
        text = 'Respond within 5 hours and deliver the report within 5 days.'
        self.assertEqual(comparison_warnings(time_leaf('response_time_hours', 5), text), [])
        self.assertEqual(comparison_warnings(time_leaf('delivery_days', 5), text), [])
        reversed_units = 'Respond within 5 days and resolve the incident within 5 hours.'
        self.assertTrue(comparison_warnings(time_leaf('response_time_hours', 5), reversed_units))
        self.assertEqual(comparison_warnings(time_leaf('resolution_time_hours', 5), reversed_units), [])
        self.assertEqual(comparison_warnings(time_leaf('response_time_hours', 5),
                                             'Respond within five (5) hours.'), [])

    def test_saved_efsa_audit_does_not_accept_days_as_hours(self):
        path = pathlib.Path(__file__).resolve().parents[1] / 'outputs/efsa-v3-ingest-audit-20261217/results.json'
        if not path.exists():
            self.skipTest('Local audit output is not distributed')
        rows = json.loads(path.read_text(encoding='utf-8'))
        mismatches = [r for r in rows if comparison_warnings(
            (r.get('result', {}).get('parsed') or {}).get('expression'), r.get('source_excerpt'))]
        self.assertTrue(any(r['page'] == 8 for r in mismatches))
        row = next(r for r in rows if r['page'] == 8)
        result = assess_extracted(row['result']['parsed'], {}, {'original_text': row['source_excerpt']})
        self.assertEqual(result['status'], 'unknown')
        self.assertNotIn('preview_status', result)


if __name__ == '__main__':
    unittest.main()
