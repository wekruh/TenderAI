"""Reproducibility, provenance and split checks for the V4 synthetic corpus."""
import json
import pathlib
import unittest
from collections import Counter

from finetune.schema import validate_target
from finetune.synthetic_v3 import SPLITS, contains_turkish_markers
from finetune.synthetic_v4 import ROOT, build, normalized


def read_split(directory, split):
    return [json.loads(line) for line in (directory / f'{split}.jsonl').read_text(encoding='utf-8').splitlines()]


class SyntheticV4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = build()
        cls.checked = {s: read_split(ROOT / 'data/finetune/v4', s) for s in SPLITS}
        cls.previous = {s: read_split(ROOT / 'data/finetune/v3', s) for s in SPLITS}

    def test_reproducible_checked_in_corpus(self):
        self.assertEqual(self.rows, self.checked)
        self.assertEqual(self.rows, build())
        self.assertEqual([len(self.rows[s]) for s in SPLITS], [2010, 46, 46])

    def test_v3_preserved(self):
        self.assertEqual(self.rows['train'][:1046], self.previous['train'])
        for s in ('valid', 'test_synthetic'):
            self.assertEqual(self.rows[s], self.previous[s])

    def test_schema_source_and_language(self):
        for split in SPLITS:
            for row in self.rows[split]:
                meta = row['metadata']
                self.assertTrue(meta['origin'].startswith('synthetic'))
                self.assertEqual([m['role'] for m in row['messages']], ['system', 'user', 'assistant'])
                self.assertFalse(validate_target(json.loads(row['messages'][2]['content'])))
                self.assertFalse(contains_turkish_markers(row['messages'][1]['content']))
                if meta.get('version') == 4:
                    self.assertEqual(split, 'train')
                    self.assertEqual(meta['source_kind'], 'synthetic')
                    self.assertEqual(meta['document'], meta['procedure'] + '-DOC')
                    self.assertIn(meta['page'], (1, 2))
                    self.assertTrue(row['messages'][1]['content'].startswith('Excerpt:\n'))

    def test_no_duplicate_excerpts_or_cross_split_procedures(self):
        seen_text = set()
        seen_proc = set()
        seen_templates = set()
        for split in SPLITS:
            procs, templates = set(), set()
            for row in self.rows[split]:
                key = normalized(row['messages'][1]['content'])
                self.assertNotIn(key, seen_text)
                seen_text.add(key)
                meta = row['metadata']
                if meta.get('version') == 4:
                    procs.add(meta['procedure'])
                    templates.add(meta['template'])
            self.assertFalse(seen_proc & procs)
            self.assertFalse(seen_templates & templates)
            seen_proc.update(procs)
            seen_templates.update(templates)

    def test_new_clauses_cover_multiple_conditions(self):
        new = [r for r in self.rows['train'] if r['metadata'].get('version') == 4]
        by_family = Counter(r['metadata']['family'] for r in new)
        self.assertGreaterEqual(len(new), 800)
        self.assertGreaterEqual(len(by_family), 20)
        targets = [json.loads(r['messages'][2]['content']) for r in new]
        self.assertTrue(any(t['expression'] and t['expression']['op'] == 'or' for t in targets))
        self.assertTrue(any(t['expression'] and t['expression']['op'] == 'and' for t in targets))
        self.assertTrue(any(t['expression'] is None for t in targets))
        self.assertTrue(any((t['expression'] or {}).get('equivalent_accepted') for t in targets))


if __name__ == '__main__':
    unittest.main()
