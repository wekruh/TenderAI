import unittest

from core.growth.compare import compare_growth


def requirement(ident, procedure='P1', lot='L1', field='cert', value=True, **extra):
    return {
        'id': ident,
        'procedure_id': procedure,
        'lot_id': lot,
        'document_id': f'doc-{ident}',
        'page': 2,
        'original_text': f'Requirement {ident}',
        'verification_status': 'draft',
        'expression': {'op': 'eq', 'field': field, 'value': value},
        **extra,
    }


class TestGrowthComparison(unittest.TestCase):
    def test_single_scenario_unions_certificate_values_with_baseline(self):
        rows = [
            requirement('iso9001', field='certs', value='ISO 9001', expression={'op': 'contains', 'field': 'certs', 'value': 'ISO 9001'}),
            requirement('iso27001', field='certs', value='ISO 27001', expression={'op': 'contains', 'field': 'certs', 'value': 'ISO 27001'}),
        ]
        baseline = {'certs': {'value': ['ISO 9001']}}
        result = compare_growth(rows, baseline, [
            {'name': 'ISO 27001', 'changes': {'certs': {'value': ['ISO 27001']}}},
        ])
        self.assertEqual(result['results']['ISO 27001']['opportunities'][0]['counts']['satisfied'], 2)
        self.assertEqual(baseline, {'certs': {'value': ['ISO 9001']}})

    def test_combined_scenario_unions_certificate_values(self):
        rows = [requirement('iso9001', field='certs', value='ISO 9001', expression={'op': 'contains', 'field': 'certs', 'value': 'ISO 9001'}), requirement('iso27001', field='certs', value='ISO 27001', expression={'op': 'contains', 'field': 'certs', 'value': 'ISO 27001'})]
        result = compare_growth(rows, {}, [
            {'name': 'ISO 9001', 'changes': {'certs': {'value': ['ISO 9001']}}},
            {'name': 'ISO 27001', 'changes': {'certs': {'value': ['ISO 27001']}}},
        ])
        combined = result['results']['Combined scenario']['opportunities'][0]
        self.assertEqual(combined['counts']['satisfied'], 2)
        cert_criteria = [x for x in combined['requirements'] if x['hypothetical']]
        self.assertEqual(cert_criteria[0]['scenario_names'], ['ISO 9001', 'ISO 27001'])

    def test_combined_scalar_conflict_is_reported_and_last_scenario_wins(self):
        result = compare_growth([requirement('staff', field='staff', value=2)], {}, [
            {'name': 'Hire one', 'changes': {'staff': {'value': 1}}},
            {'name': 'Hire two', 'changes': {'staff': {'value': 2}}},
        ])
        combined = result['results']['Combined scenario']
        self.assertEqual(combined['conflicts'], [{
            'field': 'staff', 'scenario_names': ['Hire one', 'Hire two'], 'values': [1, 2],
        }])
        criterion = combined['opportunities'][0]['requirements'][0]
        self.assertEqual(criterion['status'], 'satisfied')
        self.assertEqual(criterion['scenario_names'], ['Hire one', 'Hire two'])

    def test_not_applicable_does_not_block_but_all_not_applicable_is_not_satisfied(self):
        applicable = requirement('yes', field='cert', value=True)
        not_applicable = requirement('na', field='unused', value=True, expression={'op': 'eq', 'field': 'unused', 'value': True, 'applicable': False})
        mixed = compare_growth([applicable, not_applicable], {'cert': {'value': True}}, [])['results']['Baseline']['opportunities'][0]
        self.assertTrue(mixed['all_examined_satisfied'])
        only_na = compare_growth([not_applicable], {}, [])['results']['Baseline']['opportunities'][0]
        self.assertEqual(only_na['counts']['not_applicable'], 1)
        self.assertFalse(only_na['all_examined_satisfied'])

    def test_unknown_still_blocks_all_examined_satisfied(self):
        rows = [requirement('yes', field='cert', value=True), requirement('unknown', field='missing', value=True)]
        result = compare_growth(rows, {'cert': {'value': True}}, [])['results']['Baseline']['opportunities'][0]
        self.assertEqual(result['counts']['unknown'], 1)
        self.assertFalse(result['all_examined_satisfied'])

    def test_unknown_never_counts_as_satisfied(self):
        result = compare_growth([requirement('r1')], {}, [])['results']['Baseline']['opportunities'][0]
        self.assertEqual(result['counts']['unknown'], 1)
        self.assertEqual(result['counts']['satisfied'], 0)
        self.assertFalse(result['all_examined_satisfied'])

    def test_duplicate_notices_count_procedure_lot_once(self):
        rows = [requirement('r1', document_id='one'), requirement('r1', document_id='two')]
        result = compare_growth(rows, {'cert': {'value': True}}, [])['results']['Baseline']
        self.assertEqual(result['opportunity_count'], 1)
        self.assertEqual(len(result['opportunities'][0]['requirements']), 1)

    def test_singles_and_combined_scenario(self):
        rows = [requirement('iso', field='iso'), requirement('staff', field='staff')]
        result = compare_growth(rows, {}, [
            {'name': 'ISO 27001', 'changes': {'iso': {'value': True}}},
            {'name': 'Hire graduate', 'changes': {'staff': {'value': True}}},
        ])
        self.assertEqual(result['results']['ISO 27001']['opportunities'][0]['counts']['satisfied'], 1)
        self.assertEqual(result['results']['Hire graduate']['opportunities'][0]['counts']['satisfied'], 1)
        self.assertTrue(result['results']['Combined scenario']['opportunities'][0]['all_examined_satisfied'])

    def test_delta_correctness_and_provenance(self):
        rows = [requirement('known', field='cert'), requirement('missing', field='turnover', value=5)]
        result = compare_growth(rows, {'cert': {'value': False}}, [
            {'name': 'Certificate', 'changes': {'cert': {'value': True}}},
        ])
        delta = result['deltas']['Certificate']
        self.assertEqual([x['id'] for x in delta['criteria_newly_met']], ['known'])
        self.assertEqual([x['id'] for x in delta['criteria_still_unknown']], ['missing'])
        self.assertEqual(delta['criteria_still_unmet'], [])
        self.assertEqual(delta['opportunities_moved_to_all_examined_satisfied'], [])
        self.assertEqual(result['results']['Baseline']['opportunities'][0]['requirements'][0]['provenance']['page'], 2)

    def test_deterministic_order(self):
        rows = [requirement('z', procedure='P2'), requirement('b'), requirement('a')]
        scenarios = [{'name': 'Second', 'changes': {}}, {'name': 'First', 'changes': {}}]
        first = compare_growth(rows, {}, scenarios)
        second = compare_growth(list(reversed(rows)), {}, scenarios)
        self.assertEqual(first, second)
        self.assertEqual(list(first['results']), ['Baseline', 'Second', 'First', 'Combined scenario'])
        self.assertEqual([o['procedure_id'] for o in first['results']['Baseline']['opportunities']], ['P1', 'P2'])


if __name__ == '__main__':
    unittest.main()
