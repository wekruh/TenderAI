import importlib.util
import unittest
if not all(importlib.util.find_spec(name) for name in ('torch',)):
    raise unittest.SkipTest('Optional packages are not installed: torch')

from finetune.training_state_v7b import replay_rows


class ReplayTests(unittest.TestCase):
    def test_replay_is_deterministic_and_spans_source(self):
        rows = list(range(2010))
        selected = replay_rows(rows)
        self.assertEqual(len(selected), 700)
        self.assertEqual(selected[0], 0)
        self.assertEqual(selected[-1], 2009)
        self.assertEqual(len(set(selected)), 700)
        self.assertEqual(selected, replay_rows(rows))

    def test_rejects_insufficient_replay(self):
        with self.assertRaises(ValueError):
            replay_rows([1, 2], 700)
