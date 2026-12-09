import unittest

from core.extraction.model_extractor import assess_extracted, fact_key, required_facts, to_engine

SOURCE = {'document_id': 'EuroHPC_admin', 'page': 17, 'original_text': 'turnover clause'}
TURNOVER = {'type': 'financial_turnover', 'scope': 'company', 'mandatory': 'mandatory', 'expression': {'op': 'or', 'args': [
    {'op': 'gt', 'field': 'turnover_average', 'value': 650000, 'currency': 'EUR', 'window_years': 2},
    {'op': 'gt', 'field': 'turnover_latest_year', 'value': 650000, 'currency': 'EUR'}]}}


class TestBridge(unittest.TestCase):
    def test_fact_keys_keep_meaningful_qualifiers(self):
        self.assertEqual(fact_key({'field': 'experience_years', 'role': 'data_engineer', 'value': 3}), 'experience_years[role=data_engineer]')
        self.assertEqual(fact_key({'field': 'turnover_latest_year', 'currency': 'EUR'}), 'turnover_latest_year')
        keys = [f['key'] for f in required_facts(TURNOVER['expression'])]
        self.assertEqual(keys, ['turnover_average[window_years=2]', 'turnover_latest_year'])

    def test_to_engine_keeps_currency_and_structure(self):
        e = to_engine(TURNOVER['expression'])
        self.assertEqual(e['op'], 'or')
        self.assertEqual(e['args'][0], {'op': 'gt', 'field': 'turnover_average[window_years=2]', 'value': 650000, 'currency': 'EUR'})

    def test_assessment_alternative_and_unknown(self):
        facts = {'turnover_latest_year': {'value': 700000, 'currency': 'EUR'}}
        self.assertEqual(assess_extracted(TURNOVER, facts, SOURCE)['status'], 'satisfied')
        self.assertEqual(assess_extracted(TURNOVER, {}, SOURCE)['status'], 'unknown')
        wrong_currency = {'turnover_latest_year': {'value': 700000, 'currency': 'USD'}}
        self.assertEqual(assess_extracted(TURNOVER, wrong_currency, SOURCE)['status'], 'unknown')
        low = {'turnover_latest_year': {'value': 600000, 'currency': 'EUR'}, 'turnover_average[window_years=2]': {'value': 1, 'currency': 'EUR'}}
        self.assertEqual(assess_extracted(TURNOVER, low, SOURCE)['status'], 'not_satisfied')

    def test_result_is_always_provisional(self):
        r = assess_extracted(TURNOVER, {'turnover_latest_year': {'value': 700000, 'currency': 'EUR'}}, SOURCE)
        self.assertTrue(r['provisional'])

    def test_invalid_or_null_output_is_unknown(self):
        self.assertEqual(assess_extracted(None, {}, SOURCE)['status'], 'unknown')
        bad = {**TURNOVER, 'expression': {'op': 'ge', 'field': 'revenue', 'value': 1}}
        self.assertEqual(assess_extracted(bad, {}, SOURCE)['reason'], 'model output failed schema validation')
        null = {**TURNOVER, 'expression': None}
        self.assertEqual(assess_extracted(null, {}, SOURCE)['status'], 'unknown')

    def test_contains_needs_list_fact(self):
        cert = {'type': 'certification', 'scope': 'company', 'mandatory': 'mandatory',
                'expression': {'op': 'contains', 'field': 'certifications', 'value': 'ISO 27001', 'equivalent_accepted': True}}
        self.assertEqual(required_facts(cert['expression'])[0]['kind'], 'list')
        self.assertEqual(assess_extracted(cert, {'certifications': {'value': ['ISO 9001', 'ISO 27001']}}, SOURCE)['status'], 'satisfied')


if __name__ == '__main__':
    unittest.main()
