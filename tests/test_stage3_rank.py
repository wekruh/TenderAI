import unittest
from scripts.stage3_rank import metrics, normalize, rank_of


class RankTests(unittest.TestCase):
    def test_metrics(self):
        self.assertEqual(metrics([1, 2, 0])["mrr"], 0.5)
        self.assertEqual(metrics([1, 2, 0])["hit@3"], 2 / 3)
        with self.assertRaises(ValueError):
            metrics([])

    def test_rank(self):
        self.assertEqual(rank_of(["a", "b"], lambda x: x == "b"), 2)
        self.assertEqual(rank_of(["a"], lambda x: x == "b"), 0)

    def test_normalize(self):
        self.assertEqual(normalize("one\n two"), "one two")
