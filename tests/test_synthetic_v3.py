import json
import pathlib
import re
import unittest

from finetune.schema import validate_target
from finetune.synthetic_v3 import FAMILIES, SPLITS, build, contains_turkish_markers

ROOT = pathlib.Path(__file__).resolve().parents[1]


def key(row):
    return re.sub(r'\W+', '', row['messages'][1]['content'].lower())


class SyntheticV3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = build()

    def test_reproducible_and_checked_in(self):
        self.assertEqual(self.rows, build())
        for split in SPLITS:
            path = ROOT / 'data/finetune/v3' / f'{split}.jsonl'
            actual = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
            self.assertEqual(actual, self.rows[split])

    def test_schema_and_split_isolation(self):
        inputs = {}
        templates = {}
        for split, rows in self.rows.items():
            inputs[split] = {key(row) for row in rows}
            templates[split] = {row['metadata']['template'] for row in rows
                                if row['metadata'].get('version') == 3}
            for row in rows:
                self.assertTrue(row['metadata']['origin'].startswith('synthetic'))
                self.assertEqual(validate_target(json.loads(row['messages'][-1]['content'])), [])
                self.assertFalse(contains_turkish_markers(row['messages'][1]['content']))
        for a, b in (('train', 'valid'), ('train', 'test_synthetic'), ('valid', 'test_synthetic')):
            self.assertFalse(inputs[a] & inputs[b])
            self.assertFalse(templates[a] & templates[b])

    def test_heldout_families_and_semantics(self):
        for split in ('valid', 'test_synthetic'):
            by_family = {r['metadata']['family']: json.loads(r['messages'][-1]['content'])
                         for r in self.rows[split]}
            self.assertEqual(set(by_family), set(FAMILIES))
            self.assertEqual(by_family['turnover_choice']['expression']['op'], 'or')
            self.assertEqual(by_family['staff_count_and_years']['expression']['op'], 'and')
            self.assertTrue(by_family['equivalent']['expression']['equivalent_accepted'])
            for family in ('award_weight', 'administrative_deadline', 'vague_experience', 'quality_threshold'):
                self.assertIsNone(by_family[family]['expression'])
            self.assertEqual(by_family['quality_threshold']['mandatory'], 'mandatory')
            self.assertEqual(by_family['award_weight']['mandatory'], 'optional')

    def test_no_real_test_shingle_in_training(self):
        from finetune.leakage import find_leaks
        real = [json.loads(line) for line in
                (ROOT / 'data/finetune/test_real.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual(find_leaks(real, [ROOT / 'data/finetune/v3/train.jsonl']), [])

    def test_smoke_selection_uses_only_new_synthetic_rows(self):
        from finetune.train_mps_smoke import select_rows
        selected = select_rows(self.rows['train'], ['turnover_choice', 'vague_experience'])
        self.assertEqual([r['metadata']['family'] for r in selected], ['turnover_choice', 'vague_experience'])
        self.assertTrue(all(r['metadata']['version'] == 3 for r in selected))
        with self.assertRaises(ValueError):
            select_rows(self.rows['train'], ['missing_family'])

    def test_language_filter_handles_mixed_and_english_rows(self):
        self.assertTrue(contains_turkish_markers('English suffix. İsteklinin belgesi olmalıdır.'))
        self.assertTrue(contains_turkish_markers('The amount is 500 Türk Lirası.'))
        self.assertTrue(contains_turkish_markers('isteklinin belgesi olmalidir'))
        self.assertFalse(contains_turkish_markers('The bidder must have a Turkish language certificate.'))


if __name__ == '__main__':
    unittest.main()
