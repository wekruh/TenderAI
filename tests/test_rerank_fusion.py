"""Reranking modes: 'replace' (default, recorded experiments) and 'fuse' (app default)."""
import importlib.util
import math
import sqlite3
import unittest

import core.retrieval.search as S
from core.retrieval.search import Search, SearchResults


TEXTS = {'d0': 'text zero', 'd1': 'text one', 'd2': 'text two', 'd3': 'text three', 'd4': 'text four'}


class FakeEmbed:
    def encode(self, texts, **kwargs):
        return [[1.0] for _ in texts]


class FakeCollection:
    """Dense order is d0, d1, d2, d3, d4 (first-stage ranks 1 to 5)."""

    def count(self):
        return len(TEXTS)

    def query(self, **kwargs):
        return {'ids': [list(TEXTS)]}


class FakeCrossEncoder:
    def __init__(self, scores_by_text):
        self.scores_by_text = scores_by_text
        self.calls = []

    def predict(self, pairs, **kwargs):
        self.calls.append(kwargs)
        return [self.scores_by_text[text] for _, text in pairs]


def make_search(scores_by_text):
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    db.executescript('''
        create table documents(id text, procedure_id text, lot_id text, version text);
        create table chunks(id text, document_id text, page int, strategy text, parent_id text, text text);
        create table pages(document_id text, page int, text text);
    ''')
    for ident, text in TEXTS.items():
        db.execute('insert into documents values(?,?,?,?)', ('doc_' + ident, None, None, None))
        db.execute('insert into chunks values(?,?,?,?,?,?)',
                   (ident, 'doc_' + ident, 1, 'fixed', 'parent_' + ident, text))
    db.commit()
    s = Search.__new__(Search)
    s.db, s.col, s.embed = db, FakeCollection(), FakeEmbed()
    s._cross = FakeCrossEncoder(scores_by_text)
    return s


def order(hits):
    return [hit['id'] for hit in hits]


# Reranker scores: ranks d1, d3, d2, d4, d0 (1 to 5).
VALID = {'text zero': 0.1, 'text one': 0.9, 'text two': 0.5, 'text three': 0.7, 'text four': 0.2}
# d1 has no usable score; ranks among the valid ones: d0 (0.9), d3 (0.5), d2 (0.3), d4 (0.2).
WITH_INVALID = {'text zero': 0.9, 'text one': float('nan'), 'text two': 0.3,
                'text three': 0.5, 'text four': 0.2}


class ReplaceModeTests(unittest.TestCase):
    def test_default_mode_keeps_reranker_order_and_has_no_fused_score(self):
        s = make_search(VALID)
        hits = s.search('question', k=5, hybrid=False, parent=False, rerank=True)
        self.assertEqual(order(hits), ['d1', 'd3', 'd2', 'd4', 'd0'])
        self.assertTrue(all('fused_score' not in hit for hit in hits))
        self.assertEqual(hits[0]['rerank_score'], 0.9)

    def test_explicit_replace_matches_default(self):
        default = make_search(VALID).search('question', k=5, hybrid=False, parent=False, rerank=True)
        explicit = make_search(VALID).search('question', k=5, hybrid=False, parent=False, rerank=True,
                                             rerank_mode='replace')
        self.assertEqual(order(default), order(explicit))

    def test_pre_rerank_is_the_first_stage_order_in_both_modes(self):
        for mode in ('replace', 'fuse'):
            hits = make_search(VALID).search('question', k=5, hybrid=False, parent=False, rerank=True,
                                             rerank_mode=mode)
            self.assertEqual([row['document_id'] for row in hits.pre_rerank],
                             ['doc_d0', 'doc_d1', 'doc_d2', 'doc_d3', 'doc_d4'])

    def test_predict_gets_no_max_length_argument(self):
        s = make_search(VALID)
        s.search('question', k=5, hybrid=False, parent=False, rerank=True)
        self.assertEqual(s._cross.calls, [{'batch_size': 8}])


class FuseModeTests(unittest.TestCase):
    def test_fused_order_combines_search_rank_and_reranker_rank(self):
        hits = make_search(VALID).search('question', k=5, hybrid=False, parent=False, rerank=True,
                                         rerank_mode='fuse')
        # Hand-computed RRF (k=60): d0 1/61+1/65, d1 1/62+1/61, d2 1/63+1/63, d3 1/64+1/62, d4 1/65+1/64.
        self.assertEqual(order(hits), ['d1', 'd0', 'd3', 'd2', 'd4'])
        expected = {'d0': 1 / 61 + 1 / 65, 'd1': 1 / 62 + 1 / 61, 'd2': 2 / 63,
                    'd3': 1 / 64 + 1 / 62, 'd4': 1 / 65 + 1 / 64}
        for hit in hits:
            self.assertTrue(math.isclose(hit['fused_score'], expected[hit['id']], rel_tol=1e-12))
            self.assertEqual(hit['rerank_score'], VALID[TEXTS[hit['id']]])

    def test_fused_order_differs_from_reranker_only_order(self):
        replace = make_search(VALID).search('question', k=5, hybrid=False, parent=False, rerank=True)
        fused = make_search(VALID).search('question', k=5, hybrid=False, parent=False, rerank=True,
                                          rerank_mode='fuse')
        self.assertNotEqual(order(replace), order(fused))

    def test_invalid_score_keeps_only_its_search_rank(self):
        s = make_search(WITH_INVALID)
        hits = s.search('question', k=5, hybrid=False, parent=False, rerank=True, rerank_mode='fuse')
        self.assertEqual(order(hits), ['d0', 'd3', 'd2', 'd4', 'd1'])
        invalid = next(hit for hit in hits if hit['id'] == 'd1')
        self.assertIsNone(invalid['rerank_score'])
        self.assertTrue(math.isclose(invalid['fused_score'], 1 / 62, rel_tol=1e-12))
        self.assertTrue(hits.rerank_warning)
        self.assertIn('search rank', hits.rerank_warning)

    def test_all_invalid_scores_keep_search_order(self):
        scores = {text: float('nan') for text in TEXTS.values()}
        hits = make_search(scores).search('question', k=5, hybrid=False, parent=False, rerank=True,
                                          rerank_mode='fuse')
        self.assertEqual(order(hits), ['d0', 'd1', 'd2', 'd3', 'd4'])
        self.assertTrue(hits.rerank_warning)

    def test_fuse_with_parent_context_keeps_the_context_field(self):
        s = make_search(VALID)
        hits = s.search('question', k=2, hybrid=False, parent=True, rerank=True, rerank_mode='fuse')
        self.assertEqual(len(hits), 2)
        self.assertTrue(all('context' in hit for hit in hits))

    def test_comparison_path_passes_the_mode_to_each_subquery(self):
        s = make_search(VALID)
        calls = []

        def recorder(query, procedure_ids=None, **kwargs):
            calls.append((procedure_ids, kwargs.get('rerank_mode')))
            return SearchResults()

        original = S.comparison_queries
        S.comparison_queries = lambda query, procedures: [(p, query + ' ' + p) for p in procedures]
        try:
            s.search = recorder
            Search.search(s, 'question', k=5, procedure_ids=['P1', 'P2'], focus=True, parent=True,
                          rerank=True, rerank_mode='fuse')
        finally:
            S.comparison_queries = original
            del s.search
        self.assertEqual(sorted(calls), [(['P1'], 'fuse'), (['P2'], 'fuse')])


class ModeValidationTests(unittest.TestCase):
    def test_unknown_mode_is_rejected_with_and_without_reranking(self):
        for rerank in (True, False):
            s = make_search(VALID)
            with self.assertRaises(ValueError):
                s.search('question', hybrid=False, parent=False, rerank=rerank, rerank_mode='rrf')
            self.assertEqual(s._cross.calls, [])

    def test_unknown_mode_is_rejected_on_the_comparison_path(self):
        s = make_search(VALID)
        original = S.comparison_queries
        S.comparison_queries = lambda query, procedures: [(p, query) for p in procedures]
        try:
            with self.assertRaises(ValueError):
                Search.search(s, 'question', procedure_ids=['P1', 'P2'], focus=True, parent=True,
                              rerank_mode='average')
        finally:
            S.comparison_queries = original

    def test_mode_names_are_fixed(self):
        self.assertEqual(S.RERANK_MODES, ('replace', 'fuse'))
        self.assertEqual(S.FUSION_K, 60)


class AppSettingsArtifactTests(unittest.TestCase):
    """results/retrieval/*.json must match the measured app-settings facts and the page text."""

    @classmethod
    def setUpClass(cls):
        import json
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        cls.root = root
        cls.summary = json.loads((root / 'results/retrieval/app_settings.json').read_text(encoding='utf-8'))
        cls.cases = [json.loads(line) for line in
                     (root / 'results/retrieval/app_settings_per_case.jsonl').read_text(encoding='utf-8').splitlines()
                     if line.strip()]

    def test_focus_rows_reproduce_the_measured_values(self):
        rows = {row['id']: row for row in self.summary['rows']}
        expected = {'focus_no_reranker': (0.9474, 1.0, 0.8553),
                    'reranker_replaces_order': (0.8684, 0.9211, 0.7412),
                    'app_default_fused': (0.9474, 0.9474, 0.8421)}
        for key, (r3, r5, mrr) in expected.items():
            self.assertEqual((rows[key]['recall@3'], rows[key]['recall@5'], rows[key]['mrr@5']), (r3, r5, mrr), key)
            self.assertEqual(rows[key]['n'], 19)
        self.assertEqual(self.summary['questions'], 19)

    @unittest.skipUnless(importlib.util.find_spec('altair'), 'altair is not installed')
    def test_fused_moves_match_the_text_on_the_page(self):
        from app.results_page import _app_moves
        up, down, same = _app_moves(self.cases)
        self.assertEqual(up, ['D05', 'D13'])
        self.assertEqual(down, ['D10'])
        self.assertEqual(len(same), 16)

    def test_bge_rows_are_copied_and_marked_as_not_rerun(self):
        tried = self.summary['tried_models']
        self.assertIn('does not rerun', tried['note'])
        self.assertEqual({row['model'] for row in tried['rows']}, {'BAAI/bge-reranker-base'})
        self.assertTrue(all(len(row['revision']) == 40 for row in tried['rows']))

    def test_saved_files_have_no_absolute_local_paths(self):
        import re
        for name in ('app_settings.json', 'app_settings_per_case.jsonl'):
            text = (self.root / 'results/retrieval' / name).read_text(encoding='utf-8')
            self.assertIsNone(re.search(r'[A-Za-z]:[\\/]|/Users/|/home/', text), name)


class FlowComparisonTests(unittest.TestCase):
    def test_after_score_is_the_fused_score_that_orders_the_list(self):
        from app.flow_ui import rerank_comparison_rows
        before = [{'document_id': 'a', 'page': 1, 'retrieval_score': 0.2},
                  {'document_id': 'b', 'page': 2, 'retrieval_score': 0.1}]
        after = [{'document_id': 'b', 'page': 2, 'retrieval_score': 0.1, 'rerank_score': 0.9, 'fused_score': 0.0325},
                 {'document_id': 'a', 'page': 1, 'retrieval_score': 0.2, 'rerank_score': 0.4, 'fused_score': 0.0312}]
        rows = rerank_comparison_rows(before, after, {'a': 'Document A', 'b': 'Document B'})
        self.assertIn('After reranking \u00b7 fused score', rows[0])
        self.assertEqual(rows[0]['After reranking \u00b7 fused score'], 0.0325)
        self.assertEqual(rows[1]['After reranking \u00b7 fused score'], 0.0312)
        self.assertEqual(rows[0]['Before reranking \u00b7 search score'], 0.2)


if __name__ == '__main__':
    unittest.main()
