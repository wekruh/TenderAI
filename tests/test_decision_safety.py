"""Regression tests for incomplete source expressions and duplicate excerpts."""
import unittest

from core.decision_engine.source_groups import group_source_rows
from core.decision_engine.validated import assess_requirement, evaluate
from core.growth.compare import compare_growth


def requirement(**changes):
    return {'id': 'r1', 'procedure_id': 'P', 'document_id': 'doc', 'page': 36,
            'original_text': 'Two separate EU hosting environments with failover.',
            'verification_status': 'machine_extracted',
            'expression': {'op': 'eq', 'field': 'data_location', 'value': 'EU'}, **changes}


class DecisionSafetyTests(unittest.TestCase):
    def test_incomplete_draft_never_establishes_satisfaction(self):
        result = assess_requirement(requirement(), {'data_location': {'value': 'EU'}})
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['preview_status'], 'satisfied')
        self.assertTrue(result['provisional'])

    def test_rejected_expression_is_never_previewed(self):
        result = assess_requirement(requirement(verification_status='rejected'),
                                    {'data_location': {'value': 'EU'}})
        self.assertEqual(result['status'], 'unknown')
        self.assertNotIn('preview_status', result)

    def test_missing_or_conflicting_document_scope_blocks_reviewed_result(self):
        facts = {'data_location': {'value': 'EU'}}
        for changes in ({'document_procedure_id': None}, {'document_procedure_id': 'OTHER'},
                        {'document_lot_id': 'L1'},
                        {'lot_id': 'L1', 'document_lot_id': 'L2'}):
            r = requirement(verification_status='human_verified', **changes)
            self.assertEqual(assess_requirement(r, facts)['status'], 'unknown')

    def test_reviewed_expression_still_requires_qualifiers(self):
        expr = {'op': 'ge', 'field': 'projects', 'value': 2, 'window_years': 3, 'leading_role': True}
        self.assertEqual(evaluate(expr, {'projects': {'value': 3}}), 'unknown')
        self.assertEqual(evaluate(expr, {'projects': {'value': 3, 'window_years': 3, 'leading_role': True}}), 'satisfied')

    def test_equivalence_cannot_be_inferred_from_missing_certificate(self):
        expr = {'op': 'contains', 'field': 'certs', 'value': 'ISO 27001', 'equivalent_accepted': True}
        self.assertEqual(evaluate(expr, {'certs': {'value': ['ISO 9001']}}), 'unknown')
        self.assertEqual(evaluate(expr, {'certs': {'value': ['ISO 27001']}}), 'satisfied')

    def test_duplicate_source_rows_count_once_and_conflicts_stay_unknown(self):
        a = requirement()
        b = requirement(id='r2', expression={'op': 'eq', 'field': 'data_location', 'value': 'US'})
        grouped = group_source_rows([a, b])
        self.assertEqual(len(grouped), 1)
        self.assertEqual(grouped[0]['source_row_ids'], ['r1', 'r2'])
        self.assertTrue(grouped[0]['source_conflict'])
        self.assertEqual(assess_requirement(grouped[0], {'data_location': {'value': 'EU'}})['status'], 'unknown')
        result = compare_growth([a, b], {'data_location': {'value': 'EU'}}, [])['results']['Baseline']
        counts = result['opportunities'][0]['counts']
        self.assertEqual(counts['unknown'], 1)
        self.assertEqual(counts['satisfied'], 0)

    def test_identical_expressions_prefer_reviewed_without_modifying_inputs(self):
        draft = requirement()
        reviewed = requirement(id='r2', verification_status='human_verified')
        grouped = group_source_rows([draft, reviewed])
        self.assertEqual(grouped[0]['id'], 'r2')
        self.assertNotIn('source_row_ids', draft)
        self.assertEqual(assess_requirement(grouped[0], {'data_location': {'value': 'EU'}})['status'], 'satisfied')

    def test_different_versions_are_not_collapsed(self):
        self.assertEqual(len(group_source_rows([requirement(version='1'), requirement(id='r2', version='2')])), 2)

    def test_nested_scenario_facts_are_marked_hypothetical(self):
        r = requirement(verification_status='human_verified', expression={
            'op': 'and', 'args': [{'op': 'eq', 'field': 'staff', 'value': 2}]})
        result = compare_growth([r], {}, [{'name': 'Hire', 'changes': {'staff': {'value': 2}}}])
        criterion = result['results']['Hire']['opportunities'][0]['requirements'][0]
        self.assertTrue(criterion['hypothetical'])
        self.assertEqual(criterion['scenario_names'], ['Hire'])

    def test_invalid_expression_cannot_pass(self):
        r = requirement(verification_status='human_verified', expression={'op': 'and', 'args': [None]})
        self.assertEqual(assess_requirement(r, {})['status'], 'unknown')


if __name__ == '__main__':
    unittest.main()
