import unittest

from core.retrieval.page_fusion import page_fusion


class PageFusionTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{'document': 'a', 'page': 1, 'text': 'one'},
                     {'document': 'a', 'page': 1, 'text': 'two'},
                     {'document': 'a', 'page': 2, 'text': 'three'},
                     {'document': 'b', 'page': 1, 'text': 'four'}]

    def test_pages_are_deduplicated_and_keep_dense_context(self):
        hits = page_fusion(self.rows, [8, 7, 2, 0], [.1, .9, .8, .7], 5)
        self.assertEqual(len(hits), 3)
        self.assertEqual(hits[0]['text'], 'two')
        self.assertEqual(len({(r['document'], r['page']) for r in hits}), 3)

    def test_invalid_scores_fail_closed(self):
        with self.assertRaises(ValueError):
            page_fusion(self.rows, [1], [1])
        with self.assertRaises(ValueError):
            page_fusion(self.rows, [1, 2, float('nan'), 4], [1, 2, 3, 4])

    def test_empty_and_limit(self):
        self.assertEqual(page_fusion([], [], []), [])
        self.assertEqual(len(page_fusion(self.rows, [0]*4, [0]*4, 1)), 1)
        self.assertEqual(page_fusion(self.rows, [0]*4, [0]*4, 0), [])
