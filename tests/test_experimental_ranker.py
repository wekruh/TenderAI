import unittest
from core.retrieval.experimental_ranker import word_chunks, reciprocal_rank_fusion
from scripts.benchmark_cpu_retrieval import measure, chunk_pages


class ExperimentalRankerTests(unittest.TestCase):
    def test_chunk_overlap_and_bounds(self):
        self.assertEqual(word_chunks("a b c d e", 3, 1), ["a b c", "c d e"])
        self.assertEqual(word_chunks("", 3, 1), [])
        with self.assertRaises(ValueError):
            word_chunks("a", 2, 2)

    def test_fusion_is_deterministic(self):
        self.assertEqual(reciprocal_rank_fusion([2, 1], [1, 2]), [1, 2])

    def test_page_measurement(self):
        pages = [{"document": "d", "page": 2, "text": "a b c"}]
        chunks = chunk_pages(pages, 2, 1)
        result = measure(chunks, {("d", 2), ("d", 3)})
        self.assertEqual(result["first_rank"], 1)
        self.assertEqual(result["recall"], 0.5)
