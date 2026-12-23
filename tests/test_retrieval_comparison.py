import unittest
from unittest.mock import patch

from core.retrieval.search import Search, SearchResults


class ComparisonSearchTests(unittest.TestCase):
    def test_interleaves_scoped_results_with_provenance(self):
        search = Search.__new__(Search)
        calls = []

        def scoped(query, procedure_ids, k, **kwargs):
            proc = procedure_ids[0]
            calls.append((query, proc, kwargs))
            return SearchResults(
                [{'document_id': proc + str(i), 'page': i, 'procedure_id': proc,
                  'context': 'source'} for i in range(1, k + 1)],
                scope_unknown_documents_skipped=1)

        search.search = scoped
        hits = search.search_comparison('Compare the costs of A and B', ['A', 'B'], k=3,
                                        rerank=False, lot='L')
        self.assertEqual([h['procedure_id'] for h in hits], ['A', 'B', 'A'])
        self.assertEqual([h['page'] for h in hits], [1, 1, 2])
        self.assertEqual([c[1] for c in calls], ['A', 'B'])
        self.assertTrue(all(c[2]['lot'] == 'L' and c[2]['focus'] for c in calls))
        self.assertEqual(hits.scope_unknown_documents_skipped, 1)
        self.assertEqual(hits.scope['procedure_ids'], ['A', 'B'])

    def test_explicit_comparison_dispatches_only_when_focused(self):
        search = Search.__new__(Search)
        expected = SearchResults()
        with patch.object(search, 'search_comparison', return_value=expected) as compare:
            self.assertIs(search.search('Compare costs of A and B', procedure_ids=['A', 'B'],
                                        focus=True), expected)
        compare.assert_called_once()

    def test_rejects_unidentified_procedure(self):
        search = Search.__new__(Search)
        with self.assertRaises(ValueError):
            search.search_comparison('Compare costs of A and B', ['A', 'C'])
        self.assertEqual(search.search_comparison('Compare costs of A and B', ['A', 'B'], k=0), [])


if __name__ == '__main__':
    unittest.main()
