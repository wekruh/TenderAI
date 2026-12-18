import json
import unittest

from scripts.compare_frozen_predictions import compare


class FrozenComparisonTests(unittest.TestCase):
    def test_recomputes_scores_and_rejects_mismatched_reference(self):
        ref = dict(type='other', scope='unknown', mandatory='unclear', expression=None)
        a = {'id': 'a', 'reference': ref, 'raw_output': json.dumps(ref)}
        b = {**a, 'raw_output': 'invalid'}
        result = compare({'a': a}, {'a': b})
        self.assertEqual(result['left']['exact'], 1)
        self.assertEqual(result['transitions']['exact']['lost'], ['a'])
        with self.assertRaises(ValueError):
            compare({'a': a}, {'a': {**b, 'reference': {}}})


if __name__ == '__main__':
    unittest.main()
