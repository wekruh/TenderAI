import unittest

from core.extraction.model_extractor import assess_extracted, comparison_warnings, fact_key, required_facts, to_engine

SOURCE = {'document_id': 'EuroHPC_admin', 'page': 17,
          'original_text': ('The tenderer must have average annual turnover above EUR 650,000 over the last two financial years, '
                            'or annual turnover above EUR 650,000 in the latest financial year.')}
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
        self.assertEqual(assess_extracted(TURNOVER, facts, SOURCE)['status'], 'unknown')
        self.assertEqual(assess_extracted(TURNOVER, facts, SOURCE)['preview_status'], 'satisfied')
        self.assertEqual(assess_extracted(TURNOVER, {}, SOURCE)['status'], 'unknown')
        wrong_currency = {'turnover_latest_year': {'value': 700000, 'currency': 'USD'}}
        self.assertEqual(assess_extracted(TURNOVER, wrong_currency, SOURCE)['status'], 'unknown')
        low = {'turnover_latest_year': {'value': 600000, 'currency': 'EUR'}, 'turnover_average[window_years=2]': {'value': 1, 'currency': 'EUR'}}
        self.assertEqual(assess_extracted(TURNOVER, low, SOURCE)['preview_status'], 'not_satisfied')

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
        source = {**SOURCE, 'original_text': 'The tenderer must have ISO 27001 certification or equivalent.'}
        result = assess_extracted(cert, {'certifications': {'value': ['ISO 9001', 'ISO 27001']}}, source)
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['preview_status'], 'satisfied')


class TestSourceComparisonWarnings(unittest.TestCase):
    TEXT = ('The tenderer must have average annual turnover above EUR 650,000 over the last two financial years, '
            'or annual turnover above EUR 650,000 in the latest financial year.')

    def test_turnover_alternative_and_period(self):
        self.assertFalse(comparison_warnings(TURNOVER['expression'], self.TEXT))
        average = TURNOVER['expression']['args'][0]
        self.assertTrue(comparison_warnings(average, self.TEXT))
        self.assertTrue(comparison_warnings({'op': 'and', 'args': TURNOVER['expression']['args']}, self.TEXT))
        latest = TURNOVER['expression']['args'][1]
        self.assertTrue(comparison_warnings({'op': 'or', 'args': [average, {**latest, 'value': 700000}]}, self.TEXT))
        for years in (None, 3):
            wrong = {**average, 'window_years': years}
            expr = {'op': 'or', 'args': [wrong, TURNOVER['expression']['args'][1]]}
            self.assertTrue(comparison_warnings(expr, self.TEXT))
            result = assess_extracted({'type': 'financial_turnover', 'scope': 'company',
                                       'mandatory': 'mandatory', 'expression': expr}, {},
                                      {**SOURCE, 'original_text': self.TEXT})
            self.assertEqual(result['status'], 'unknown')
            self.assertNotIn('preview_status', result)

    def test_period_is_attached_to_the_relevant_subject(self):
        expr = {'op': 'ge', 'field': 'turnover_average', 'value': 12000000, 'currency': 'EUR', 'window_years': 2}
        text = ('Average yearly turnover during the past two financial years of at least EUR 12 000 000. '
                'Project references must cover the last three years.')
        self.assertFalse(comparison_warnings(expr, text))
        project = {'op': 'ge', 'field': 'similar_projects', 'value': 1, 'window_years': 3}
        self.assertFalse(comparison_warnings(project, 'At least 1 similar project operational in the last three years.'))
        self.assertTrue(comparison_warnings({**project, 'window_years': 2},
                                            'At least 1 similar project operational in the last three years.'))

    def test_explicit_comparison_boundaries(self):
        leaf = {'field': 'experience_years', 'value': 5, 'op': 'ge'}
        self.assertFalse(comparison_warnings(leaf, 'At least five (5) years of experience.'))
        self.assertTrue(comparison_warnings(leaf, 'More than five (5) years of experience.'))
        self.assertFalse(comparison_warnings({**leaf, 'op': 'le'}, 'No more than 5 years.'))
        self.assertTrue(comparison_warnings({**leaf, 'op': 'lt'}, 'At most 5 years.'))
        self.assertFalse(comparison_warnings({**leaf, 'value': 4}, 'More than five (6) years.'))
        self.assertFalse(comparison_warnings({'op': 'gt', 'field': 'similar_projects', 'value': 5},
                                             'At least 5 years of experience is required.'))
        self.assertFalse(comparison_warnings({'op': 'ge', 'field': 'staff_count', 'value': 5},
                                             'Turnover above EUR 5 is required.'))

    def test_explicit_certificate_equivalence(self):
        leaf = {'op': 'contains', 'field': 'certifications', 'value': 'ISO 27001'}
        text = 'The tenderer must have ISO 27001 certification or equivalent.'
        self.assertTrue(comparison_warnings(leaf, text))
        self.assertFalse(comparison_warnings({**leaf, 'equivalent_accepted': True}, text))
        self.assertFalse(comparison_warnings(leaf, 'The tenderer must have ISO 27001 certification.'))
        combined = 'The tenderer must have ISO 27001 certification or equivalent or be ISO 27001 compliant.'
        certified = {**leaf, 'equivalent_accepted': True}
        compliant = {**leaf, 'value': 'ISO 27001 compliant'}
        self.assertTrue(comparison_warnings(certified, combined))
        self.assertTrue(comparison_warnings({'op': 'and', 'args': [certified, compliant]}, combined))
        self.assertFalse(comparison_warnings({'op': 'or', 'args': [certified, compliant]}, combined))

    def test_unrecognized_or_unrelated_text_does_not_block(self):
        self.assertFalse(comparison_warnings(TURNOVER['expression'], 'No period is stated here.'))
        self.assertFalse(comparison_warnings(TURNOVER['expression'], None))


class TestPreviewGrounding(unittest.TestCase):
    def assess(self, expression, text, facts=None):
        parsed = {'type': 'other', 'scope': 'company', 'mandatory': 'mandatory', 'expression': expression}
        return assess_extracted(parsed, facts or {}, {**SOURCE, 'original_text': text})

    def assert_abstains(self, expression, text, facts=None):
        result = self.assess(expression, text, facts)
        self.assertEqual(result['status'], 'unknown')
        self.assertNotIn('preview_status', result)

    def test_invented_alternative_cannot_produce_satisfied_preview(self):
        expression = {'op': 'or', 'args': [
            {'op': 'ge', 'field': 'similar_projects', 'value': 3},
            {'op': 'ge', 'field': 'staff_count', 'value': 1}]}
        self.assert_abstains(expression, 'The tenderer must have at least 3 similar projects.',
                              {'similar_projects': {'value': 0}, 'staff_count': {'value': 1}})

    def test_wrong_currency_threshold_role_and_negation_abstain(self):
        money = {'op': 'gt', 'field': 'turnover_latest_year', 'value': 500000, 'currency': 'USD'}
        text = 'The tenderer must have turnover above EUR 500000 in the latest financial year.'
        self.assert_abstains(money, text)
        self.assert_abstains({**money, 'currency': 'EUR', 'value': 900000}, text)
        self.assert_abstains({**money, 'currency': 'EUR'}, 'The tenderer must not have turnover above EUR 500000 in the latest financial year.')
        result = self.assess({**money, 'currency': 'EUR'}, text,
                             {'turnover_latest_year': {'value': 600000, 'currency': 'EUR'}})
        self.assertEqual(result['preview_status'], 'satisfied')
        experience = {'op': 'ge', 'field': 'experience_years', 'value': 5, 'role': 'project_manager'}
        self.assert_abstains(experience, 'The data engineer must have at least 5 years of experience.')

    def test_correct_and_incorrect_connectives(self):
        leaves = [{'op': 'ge', 'field': 'similar_projects', 'value': 3},
                  {'op': 'ge', 'field': 'staff_count', 'value': 5}]
        text = 'The tenderer must have at least 3 similar projects and at least 5 employees.'
        self.assert_abstains({'op': 'or', 'args': leaves}, text)
        result = self.assess({'op': 'and', 'args': leaves}, text,
                             {'similar_projects': {'value': 3}, 'staff_count': {'value': 5}})
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['preview_status'], 'satisfied')

    def test_equivalence_is_preserved_and_unknown_without_exact_certificate(self):
        leaf = {'op': 'contains', 'field': 'certifications', 'value': 'ISO 27001', 'equivalent_accepted': True}
        self.assertTrue(to_engine(leaf)['equivalent_accepted'])
        result = self.assess(leaf, 'The tenderer must have ISO 27001 certification or equivalent.',
                             {'certifications': {'value': ['Other security certificate']}})
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['preview_status'], 'unknown')
        self.assert_abstains(leaf, 'The tenderer must have ISO 27001 certification.')

    def test_different_subjects_with_same_number_do_not_conflict(self):
        expression = {'op': 'and', 'args': [
            {'op': 'ge', 'field': 'staff_count', 'value': 5},
            {'op': 'gt', 'field': 'experience_years', 'value': 5, 'role': 'engineer'}]}
        text = 'The tenderer must have at least 5 employees and more than 5 years of experience.'
        self.assertFalse(comparison_warnings(expression, text))


if __name__ == '__main__':
    unittest.main()
