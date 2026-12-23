import unittest
from scripts.summarize_v5_stage_ablation import summarize


class StageSummaryTests(unittest.TestCase):
    def test_rejects_different_cases(self):
        with self.assertRaises(ValueError):
            summarize({'a': {}}, {'b': {}})

    def test_rejects_different_references(self):
        with self.assertRaises(ValueError):
            summarize({'a': {'reference': {}}}, {'a': {'reference': {'x': 1}}})
