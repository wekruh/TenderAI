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


class ScopedFakeSearch:
    """Out-of-scope page first unless the search is scoped; rerank scores include a NaN."""

    def __init__(self, cases):
        self.gold = {c['question']: sorted(c['gold'])[0] for c in cases}
        self.scopes = []

    def search(self, query, k, strategy, hybrid, parent, rerank, procedure_ids=None):
        self.scopes.append(procedure_ids)
        doc, page = self.gold[query]
        other = {'document_id': 'e' * 64, 'page': 7, 'retrieval_score': 0.03}
        gold = {'document_id': doc, 'page': page, 'retrieval_score': 0.02}
        if rerank:
            other['rerank_score'], gold['rerank_score'] = float('nan'), 4.5
        return [gold] if procedure_ids else [other, gold]


class TestScopedRetrieval(unittest.TestCase):
    def test_scope_configs_records_scores_and_nan(self):
        from core.evaluation.rag_experiments import SCOPED_CONFIGS
        cases = retrieval_cases(load())
        fake = ScopedFakeSearch(cases)
        summary, per_case = run_retrieval(fake, cases, scope=True)
        self.assertEqual(set(summary), {c[0] for c in CONFIGS + SCOPED_CONFIGS})
        self.assertEqual(summary['hybrid_parent_fixed_scoped']['mrr@5'], 1.0)
        self.assertEqual(summary['hybrid_parent_fixed']['mrr@5'], 0.5)
        scoped_calls = [s for s in fake.scopes if s is not None]
        self.assertEqual(len(scoped_calls), 2 * len(cases))
        self.assertIn(['EUROHPC/2026/OP/0004'], scoped_calls)
        self.assertEqual(summary['hybrid_parent_rerank_fixed']['rerank_nonfinite'], len(cases))  # every NaN counted
        row = next(r for r in per_case if r['config'] == 'hybrid_parent_rerank_fixed')
        self.assertIsNone(row['top_hits'][0][3])
        self.assertEqual(row['top_hits'][1][3], 4.5)
        md = markdown(summary)
        self.assertIn('Scope filter', md)
        self.assertIn('Cross-encoder scores', md)

    def test_no_scope_keeps_old_shape(self):
        cases = retrieval_cases(load())
        summary, _ = run_retrieval(FakeSearch(cases), cases)
        self.assertNotIn('Scope filter', markdown(summary))

    def test_support_check_flag_is_aggregated(self):
        case = {'answer_points': ['EUR 650,000'], 'gold': {('d' * 64, 17)}, 'category': 'numeric'}
        parsed = {'answer': 'EUR 8,750,000', 'valid_citations': [], 'invalid_citations': [], 'insufficient': False,
                  'json_valid': True, 'unsupported': True}
        s = score_answer(case, parsed, {})
        self.assertTrue(s['hidden_by_support_check'])
        self.assertEqual(aggregate_generation([s])['hidden_by_support_check'], 1.0)
