import unittest

from finetune.data_v8 import condition_rows, target_hash, text_hash


class ScopedDataTests(unittest.TestCase):
    def setUp(self):
        self.target = {'type': 'financial_ratio', 'scope': 'company', 'mandatory': 'mandatory',
                       'expression': {'field': 'current_ratio', 'op': 'ge', 'value': 1.2}}
        self.row = {'id': 'one', 'source': {'ocid': 'ocid-one'}, 'source_text': 'Ratio at least 1.2.',
                    'observed_positive_targets': [{'target': self.target, 'evidence': 'at least 1.2'}]}
        self.gate = {'one': {'experiment_cleared': True, 'rights_cleared': True, 'quality_cleared': True,
                             'split': 'train', 'source_text_sha256': text_hash(self.row['source_text']),
                             'cleared_target_sha256': [target_hash(self.target)]}}

    def test_scoped_positive(self):
        rows, rejected = condition_rows([self.row], self.gate, set())
        self.assertEqual(len(rows), 1)
        self.assertFalse(rejected)
        self.assertIn('Requested field: current_ratio', rows[0]['messages'][1]['content'])
        self.assertFalse(rows[0]['metadata']['human_verified'])

    def test_missing_clearance_and_overlap(self):
        self.assertFalse(condition_rows([self.row], {}, set())[0])
        self.assertFalse(condition_rows([self.row], self.gate, {'ocid-one'})[0])

    def test_changed_evidence_and_target(self):
        self.row['observed_positive_targets'][0]['evidence'] = 'invented'
        self.assertFalse(condition_rows([self.row], self.gate, set())[0])
        self.row['observed_positive_targets'][0]['evidence'] = 'at least 1.2'
        self.gate['one']['cleared_target_sha256'] = []
        self.assertFalse(condition_rows([self.row], self.gate, set())[0])

    def test_ambiguous_same_field_is_excluded(self):
        self.row['observed_positive_targets'] *= 2
        self.assertFalse(condition_rows([self.row], self.gate, set())[0])

    def test_source_tamper_fails(self):
        self.row['source_text'] += ' changed'
        with self.assertRaises(ValueError):
            condition_rows([self.row], self.gate, set())


if __name__ == '__main__':
    unittest.main()
