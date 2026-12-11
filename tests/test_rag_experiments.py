import unittest

from core.evaluation.cases import load
from core.evaluation.rag_experiments import (CONFIGS, aggregate_generation, generation_cases, markdown, point_covered,
                                             retrieval_cases, run_retrieval, sanitize_result_value, score_answer,
                                             score_ranking, truncate_document_text, unique_pages)


class FakeSearch:
    """Puts the gold page first only when reranking is on; otherwise second."""

    def __init__(self, cases):
        self.gold = {c['question']: sorted(c['gold'])[0] for c in cases}

    def search(self, query, k, strategy, hybrid, parent, rerank):
        doc, page = self.gold[query]
        other = {'document_id': 'f' * 64, 'page': 999, 'context': ''}
        gold = {'document_id': doc, 'page': page, 'context': ''}
        hits = [gold, other] if rerank else [other, other, gold]  # duplicate page tests de-duplication
        return hits[:k]


class TestRagExperiments(unittest.TestCase):
    def setUp(self):
        self.cases = retrieval_cases(load())

    def test_case_selection(self):
        self.assertGreaterEqual(len(self.cases), 10)
        self.assertTrue(all(c['gold'] for c in self.cases))
        self.assertTrue(any(c['category'] == 'insufficient' for c in generation_cases(load())))

    def test_ranking_metrics(self):
        gold = {('d', 1)}
        self.assertEqual(score_ranking([('x', 0), ('d', 1)], gold)['mrr@5'], 0.5)
        self.assertEqual(score_ranking([('d', 1)], gold)['recall@1'], 1.0)
        self.assertEqual(score_ranking([], gold)['mrr@5'], 0.0)
        self.assertEqual(unique_pages([{'document_id': 'a', 'page': 1}, {'document_id': 'a', 'page': '1'}]), [('a', 1)])

    def test_run_retrieval_compares_configs(self):
        summary, per_case = run_retrieval(FakeSearch(self.cases), self.cases)
        self.assertEqual(set(summary), {c[0] for c in CONFIGS})
        self.assertEqual(summary['hybrid_parent_rerank_fixed']['mrr@5'], 1.0)
        self.assertEqual(summary['dense_fixed']['mrr@5'], 0.5)  # duplicate page collapsed: gold is 2nd unique page
        self.assertEqual(len(per_case), len(self.cases) * len(CONFIGS))
        self.assertIn('Reranking before / after', markdown(summary))

    def test_result_sanitization_truncates_source_text_only(self):
        source = ' '.join(f'word{i}' for i in range(30))
        sanitized = sanitize_result_value({'answer': source, 'citations': [{'id': 'doc', 'page': 4, 'text': source}]})
        self.assertEqual(len(sanitized['citations'][0]['text'].removesuffix('…').split()), 25)
        self.assertTrue(sanitized['citations'][0]['text'].endswith('…'))
        self.assertEqual(sanitized['answer'], source)
        raw = '{"answer":"model answer","citations":[{"text":"' + source + '"}]}'
        safe_raw = sanitize_result_value({'raw': raw})['raw']
        self.assertIn('model answer', safe_raw)
        self.assertIn('word24…', safe_raw)

    def test_answer_scoring(self):
        self.assertTrue(point_covered('EUR 650,000', 'The threshold is 650000 EUR.'))
        self.assertFalse(point_covered('at least 3 years', 'two years'))
        case = next(c for c in generation_cases(load()) if c['id'] == 'D02')
        sha, page = sorted(case['gold'])[0]
        parsed = {'answer': 'Average turnover above EUR 650,000 over the last two financial years, or above EUR 650,000 in the latest financial year.',
                  'valid_citations': [('EuroHPC_admin', page)], 'invalid_citations': [], 'insufficient': False, 'json_valid': True}
        s = score_answer(case, parsed, {sha: 'EuroHPC_admin'})
        self.assertTrue(s['cites_gold_page'])
        self.assertGreaterEqual(s['answer_point_coverage'], 0.5)
        ins = next(c for c in generation_cases(load()) if c['category'] == 'insufficient')
        s2 = score_answer(ins, {**parsed, 'insufficient': True, 'valid_citations': []}, {})
        self.assertTrue(s2['insufficient_correct'])
        self.assertEqual(aggregate_generation([s, s2])['n'], 2)


if __name__ == '__main__':
    unittest.main()
