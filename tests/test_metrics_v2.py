import unittest
from copy import deepcopy

from finetune.metrics_v2 import score_v2


class FormattingSensitivityTests(unittest.TestCase):
    def setUp(self):
        self.ref = {
            'type': 'staff_experience', 'scope': 'staff', 'mandatory': 'mandatory',
            'expression': {'op': 'ge', 'field': 'experience_years', 'value': 5,
                           'role': 'project_manager', 'domain': 'related_projects'},
        }

    def test_identifier_display_only(self):
        pred = deepcopy(self.ref)
        pred['expression'].update(role='Project Manager', domain='related projects')
        self.assertTrue(score_v2(pred, self.ref)['exact'])
        self.assertEqual(self.ref['expression']['role'], 'project_manager')

    def test_semantic_changes_remain_distinct(self):
        for key, value in [('op', 'gt'), ('value', 6), ('role', 'director'),
                           ('domain', 'unrelated projects')]:
            pred = deepcopy(self.ref)
            pred['expression'][key] = value
            self.assertFalse(score_v2(pred, self.ref)['exact'], key)
        pred = deepcopy(self.ref)
        pred['mandatory'] = 'optional'
        self.assertFalse(score_v2(pred, self.ref)['exact'])

    def test_logic_and_invalid_schema_are_preserved(self):
        a = deepcopy(self.ref['expression'])
        b = dict(a, value=6)
        ref = dict(self.ref, expression={'op': 'and', 'args': [a, b]})
        pred = dict(ref, expression={'op': 'or', 'args': [a, b]})
        self.assertFalse(score_v2(pred, ref)['exact'])
        bad = deepcopy(self.ref)
        bad['expression']['currency'] = 'EUR'
        self.assertFalse(score_v2(bad, self.ref)['schema_valid'])
        self.assertFalse(score_v2(bad, self.ref)['exact'])

    def test_no_hyphen_or_alias_equivalence(self):
        pred = deepcopy(self.ref)
        pred['expression']['role'] = 'project-manager'
        self.assertFalse(score_v2(pred, self.ref)['exact'])


if __name__ == '__main__':
    unittest.main()
