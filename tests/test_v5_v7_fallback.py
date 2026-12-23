import unittest
from scripts.compare_v5_v7_fallback import route, source_numbers


def proposal(value):
    import json
    return json.dumps({'type': 'financial_turnover', 'scope': 'company',
                       'mandatory': 'mandatory', 'expression': {
                           'op': 'ge', 'field': 'turnover_average', 'value': value}})


class FallbackTests(unittest.TestCase):
    def test_switch_only_when_new_values_present(self):
        self.assertTrue(route('at least 1,000', proposal(2000), proposal(1000)))
        self.assertFalse(route('at least 1,000', proposal(2000), proposal(3000)))
        self.assertFalse(route('at least 1,000', proposal(1000), proposal(1000)))

    def test_invalid_output_does_not_switch(self):
        self.assertFalse(route('at least 1000', 'invalid', proposal(1000)))
        self.assertEqual(len(source_numbers('1,000 and 1000')), 1)
