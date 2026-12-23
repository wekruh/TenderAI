import json
import unittest

from scripts.compare_reserved_exploratory import compare


class ReservedComparisonTests(unittest.TestCase):
    def test_partial_type_agreement_and_missing_id(self):
        proposals = [{'id': 'a', 'proposed': {'field': 'turnover'}}]
        predictions = [{'id': 'a', 'raw_output': json.dumps({
            'type': 'financial_turnover', 'scope': 'company',
            'mandatory': 'mandatory', 'expression': None,
        })}]
        result = compare(proposals, predictions)
        self.assertEqual(result['heuristic_type_agreement'], 1)
        self.assertEqual(result['schema_valid'], 1)
        self.assertEqual(result['expression_present'], 0)
        with self.assertRaises(ValueError):
            compare(proposals, [])

    def test_duplicate_predictions_rejected(self):
        with self.assertRaises(ValueError):
            compare([{'id': 'a', 'proposed': {'field': 'turnover'}}],
                    [{'id': 'a', 'raw_output': '{}'}] * 2)
