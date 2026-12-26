"""Offline tests for the Flow presentation helpers."""
import unittest

from app.flow_ui import (describe_expression, facts_from_form, form_defaults, missing_fields, reason_label,
                         review_label, scenario_rows, status_label)
from core.decision_engine.validated import assess_requirement

TURNOVER = {'op': 'or', 'args': [
    {'op': 'gt', 'field': 'turnover_average', 'value': 650000, 'currency': 'EUR', 'window_years': 2},
    {'op': 'gt', 'field': 'turnover_latest_year', 'value': 650000, 'currency': 'EUR'}]}
REQ = {'id': 'R1', 'document_id': 'doc', 'page': 17, 'original_text': 'Average yearly turnover ...',
       'expression': TURNOVER, 'verification_status': 'human_verified'}


class FlowUiTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(status_label('not_satisfied'), 'Not satisfied')
        self.assertEqual(status_label('unknown'), 'Unknown')
        self.assertIn('not human reviewed', review_label('machine_extracted'))
        self.assertEqual(review_label('human_verified'), 'Human reviewed')

    def test_describe_expression(self):
        self.assertEqual(describe_expression(TURNOVER),
                         'average annual turnover > 650,000 EUR (2 years) OR latest-year turnover > 650,000 EUR')
        self.assertEqual(describe_expression(None), 'No structured condition')

    def test_form_round_trip_drives_the_engine(self):
        defaults = form_defaults({})
        values = {**defaults, 'turnover_average': 500000.0, 'turnover_latest_year': 600000.0}
        facts = facts_from_form({}, values, defaults)
        self.assertEqual(facts['turnover_latest_year'], {'value': 600000.0, 'currency': 'EUR'})
        self.assertEqual(assess_requirement(REQ, facts)['status'], 'not_satisfied')
        scenario = facts_from_form({}, {**form_defaults({}), 'turnover_latest_year': 700000.0}, form_defaults({}))
        self.assertEqual(assess_requirement(REQ, {**facts, **scenario})['status'], 'satisfied')

    def test_untouched_form_keeps_json_and_cleared_field_removes_fact(self):
        base = {'gdpr_compliance': {'value': True}, 'turnover_average': {'value': 1, 'currency': 'EUR'}}
        defaults = form_defaults(base)
        self.assertEqual(facts_from_form(base, dict(defaults), defaults), base)
        cleared = facts_from_form(base, {**defaults, 'turnover_average': None}, defaults)
        self.assertNotIn('turnover_average', cleared)
        self.assertIn('gdpr_compliance', cleared)

    def test_certifications_and_counts(self):
        defaults = form_defaults({})
        facts = facts_from_form({}, {**defaults, 'certifications': 'ISO 27001, ISO 9001 ', 'similar_projects': 3}, defaults)
        self.assertEqual(facts['certifications'], {'value': ['ISO 27001', 'ISO 9001']})
        self.assertEqual(facts['similar_projects'], {'value': 3})
        self.assertEqual(form_defaults(facts)['certifications'], 'ISO 27001, ISO 9001')

    def test_saved_json_numeric_types_match_form_widgets(self):
        base = {'turnover_average': {'value': 500000, 'currency': 'EUR'},
                'turnover_latest_year': {'value': 600000.0, 'currency': 'EUR'},
                'similar_projects': {'value': 1.0, 'domain': 'software_development'},
                'staff_count': {'value': 8}}
        defaults = form_defaults(base)
        self.assertIs(type(defaults['turnover_average']), float)
        self.assertIs(type(defaults['turnover_latest_year']), float)
        self.assertIs(type(defaults['similar_projects']), int)
        self.assertIs(type(defaults['staff_count']), int)
        self.assertEqual(facts_from_form(base, defaults, defaults), base)

    def test_reason_names_the_missing_fact(self):
        result = assess_requirement(REQ, {})
        self.assertEqual(missing_fields(TURNOVER, {}), ['turnover_average', 'turnover_latest_year'])
        self.assertIn('average annual turnover', reason_label(result, REQ, {}))
        self.assertIn('Source document', reason_label({'status': 'unknown', 'reason': 'missing source evidence'}, REQ, {}))
        satisfied = assess_requirement({**REQ, 'verification_status': 'machine_extracted'}, {'turnover_latest_year': {'value': 700000, 'currency': 'EUR'}})
        self.assertIn('human review', reason_label(satisfied, REQ, {}))

    def test_scenario_rows_mark_changes(self):
        def op(status):
            return {'procedure_id': 'P', 'lot_id': None, 'counts': {},
                    'requirements': [{'id': 'R1', 'text': 'turnover', 'status': status, 'provenance': {'page': 17}}]}
        growth = {'results': {'Baseline': {'opportunities': [op('not_satisfied')]},
                              'Turnover increase': {'opportunities': [op('satisfied')]}}, 'deltas': {}}
        rows = scenario_rows(growth)
        self.assertEqual(rows[0]['Current status'], 'Not satisfied')
        self.assertEqual(rows[0]['Turnover increase'], 'Satisfied')
        self.assertEqual(rows[0]['Changed'], 'Yes')
        self.assertNotIn('Procedure', rows[0])  # single procedure: column dropped


if __name__ == '__main__':
    unittest.main()
