import sqlite3
import sys
import types
import unittest

from core.retrieval.search import Search


class RowsDB:
    def __init__(self):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
            create table documents(id text,procedure_id text,lot_id text,version text);
            create table chunks(id text,document_id text,page int,strategy text,parent_id text,text text);
            create table pages(document_id text,page int,text text);
        ''')
        docs = [('a','P1','L1','V1'),('b','P2','L1','V1'),
                ('unknown',None,'L1','V1'),('unknown_lot','P1',None,'V1')]
        self.db.executemany('insert into documents values(?,?,?,?)', docs)
        chunks = [('ca','a',1,'fixed','pa','common phrase P1'),
                  ('cb','b',1,'fixed','pb','common phrase P2'),
                  ('cu','unknown',1,'fixed','pu','common phrase unknown'),
                  ('cul','unknown_lot',1,'fixed','pul','common phrase unknown lot')]
        self.db.executemany('insert into chunks values(?,?,?,?,?,?)', chunks)
        self.db.executemany('insert into pages values(?,?,?)',
                            [(d,1,'parent for '+d) for d in ('a','b','unknown','unknown_lot')])
        self.db.commit()

    def execute(self, *args):
        return self.db.execute(*args)


class Embed:
    def encode(self, texts, **kwargs):
        return [[1.0] for _ in texts]


class Collection:
    def __init__(self):
        self.queries = []

    def count(self):
        return 4

    def query(self, **kwargs):
        self.queries.append(kwargs)
        return {'ids': [['ca','cb','cu','cul']]}


class BM25:
    last_corpus = None

    def __init__(self, corpus):
        self.corpus = corpus
        type(self).last_corpus = corpus

    def get_scores(self, query):
        # This deliberately ranks every candidate; scope must constrain its corpus first.
        return [10 - i for i, _ in enumerate(self.corpus)]


class Reranker:
    def __init__(self):
        self.seen = []

    def predict(self, pairs):
        self.seen.extend(pairs)
        return list(range(len(pairs)))


class NaNReranker:
    def predict(self, pairs):
        return [float('nan') for _ in pairs]


class PromotableNaNReranker:
    class Model:
        promoted = False
        def double(self):
            self.promoted = True

    def __init__(self):
        self.model = self.Model()

    def predict(self, pairs, **kwargs):
        return list(range(len(pairs))) if self.model.promoted else [float('nan') for _ in pairs]


def searcher():
    s = Search.__new__(Search)
    s.db, s.embed, s.col, s._cross = RowsDB(), Embed(), Collection(), Reranker()
    sys.modules['rank_bm25'] = types.SimpleNamespace(BM25Okapi=BM25)
    return s


class ScopeFilterTests(unittest.TestCase):
    def test_ranking_uses_cleaned_query_without_changing_scope(self):
        s = searcher()
        seen = []
        def encode(queries, **kwargs):
            seen.extend(queries)
            return [[1.0] for _ in queries]
        s.embed.encode = encode
        question = 'What is the turnover for P1 and P2?'
        hits = s.search(question, procedure_ids=['P1'], hybrid=True, parent=True, rerank=True)
        self.assertEqual(seen, ['What is the turnover for and P2?'])
        self.assertTrue(all(query == seen[0] for query, _ in s._cross.seen))
        self.assertEqual({h['procedure_id'] for h in hits}, {'P1'})
        self.assertEqual(hits.scope['procedure_ids'], ['P1'])
        self.assertEqual(question, 'What is the turnover for P1 and P2?')

    def test_unscoped_search_does_not_remove_identifiers(self):
        s = searcher()
        seen = []
        s.embed.encode = lambda queries, **kwargs: seen.extend(queries) or [[1.0]]
        s.search('What does P1 require?', hybrid=False, rerank=False)
        self.assertEqual(seen, ['What does P1 require?'])

    def test_scope_applies_to_dense_bm25_fusion_parent_and_rerank(self):
        s = searcher()
        hits = s.search('common phrase', procedure_ids=['P1'], lot='L1',
                        hybrid=True, parent=True, rerank=True)
        self.assertTrue(hits)
        self.assertEqual({h['document_id'] for h in hits}, {'a'})
        self.assertTrue(all(h['context'] == 'parent for a' for h in hits))
        self.assertEqual({text for _, text in s._cross.seen}, {'common phrase P1'})
        where = s.col.queries[-1]['where']
        self.assertIn({'document_id': {'$in': ['a']}}, where['$and'])
        self.assertEqual(hits.scope_unknown_documents_skipped, 2)

    def test_bm25_only_stays_inside_scope(self):
        s = searcher()
        hits = s.search('common phrase', procedure_id='P1', hybrid=True, parent=False, rerank=False)
        self.assertEqual({h['document_id'] for h in hits}, {'a', 'unknown_lot'})

    def test_unknown_metadata_excluded_and_counted(self):
        s = searcher()
        hits = s.search('common phrase', procedure_ids=['P1'], hybrid=False, parent=True, rerank=False)
        self.assertEqual({h['document_id'] for h in hits}, {'a', 'unknown_lot'})
        self.assertEqual(hits.scope_unknown_documents_skipped, 1)

    def test_lot_and_version_are_both_hard_scope_constraints(self):
        s = searcher()
        hits = s.search('common phrase', procedure_ids=['P1'], lot='L1', version='V1',
                        hybrid=False, parent=False, rerank=False)
        self.assertEqual({h['document_id'] for h in hits}, {'a'})

    def test_real_metadata_shape_procedure_only_filters_every_stage(self):
        s = searcher()
        s.db.db.execute('delete from documents')
        s.db.db.execute('delete from chunks')
        docs = [('known1','EUROHPC/2026/OP/0004',None,None),
                ('known2','EUROHPC/2026/OP/0004',None,None),
                ('other','OTHER',None,None), ('no_procedure',None,None,None)]
        s.db.db.executemany('insert into documents values(?,?,?,?)', docs)
        chunks = [(f'c{i}', ident, 1, 'fixed', f'p{i}', f'common phrase {ident}')
                  for i, ident in enumerate(('known1','known2','other','no_procedure'))]
        s.db.db.executemany('insert into chunks values(?,?,?,?,?,?)', chunks)
        s.db.db.executemany('insert into pages values(?,?,?)',
                            [(ident, 1, 'parent for '+ident) for ident, *_ in docs])
        s.db.db.commit()
        hits = s.search('common phrase', procedure_ids=['EUROHPC/2026/OP/0004'],
                        hybrid=True, parent=True, rerank=True)
        expected = {'known1', 'known2'}
        self.assertEqual({h['document_id'] for h in hits}, expected)
        self.assertEqual({h['context'] for h in hits},
                         {'parent for known1', 'parent for known2'})
        self.assertEqual({text for _, text in s._cross.seen},
                         {'common phrase known1', 'common phrase known2'})
        self.assertEqual(len(BM25.last_corpus), 2)
        self.assertEqual(len(s.col.queries[-1]['where']['$and'][1]['document_id']['$in']), 2)
        self.assertEqual(hits.scope_unknown_documents_skipped, 1)

    def test_non_finite_rerank_scores_warn_and_preserve_order(self):
        s = searcher()
        s._cross = NaNReranker()
        hits = s.search('common phrase', procedure_ids=['P1'], hybrid=False,
                        parent=False, rerank=True)
        self.assertEqual([h['document_id'] for h in hits], ['a', 'unknown_lot'])
        self.assertTrue(hits.rerank_warning)
        self.assertTrue(all(h['rerank_score'] is None for h in hits))

    def test_non_finite_rerank_retries_after_float64_promotion(self):
        s = searcher()
        s._cross = PromotableNaNReranker()
        hits = s.search('common phrase', procedure_ids=['P1'], hybrid=False,
                        parent=False, rerank=True)
        self.assertTrue(s._cross.model.promoted)
        self.assertTrue(all(h['rerank_score'] is not None for h in hits))
        self.assertIsNone(hits.rerank_warning)

    def test_no_filter_preserves_previous_cross_document_behavior(self):
        s = searcher()
        hits = s.search('common phrase', hybrid=True, parent=True, rerank=False)
        self.assertEqual({h['document_id'] for h in hits}, {'a','b','unknown','unknown_lot'})
        self.assertEqual(hits.scope_unknown_documents_skipped, 0)

    def test_multi_procedure_scope_reserves_at_least_one_hit_each(self):
        s = searcher()
        s.db.db.execute('delete from documents')
        s.db.db.execute('delete from chunks')
        s.db.db.execute('delete from pages')
        docs = [('a1','P1',None,None),('a2','P1',None,None),('a3','P1',None,None),('b1','P2',None,None)]
        s.db.db.executemany('insert into documents values(?,?,?,?)', docs)
        chunks = [(f'c{i}', ident, 1, 'fixed', f'p{i}', f'common phrase {ident}')
                  for i, ident in enumerate(d[0] for d in docs)]
        s.db.db.executemany('insert into chunks values(?,?,?,?,?,?)', chunks)
        s.db.db.executemany('insert into pages values(?,?,?)', [(d[0],1,'text') for d in docs])
        s.db.db.commit()
        s.col.count = lambda: 4
        s.col.query = lambda **kwargs: {'ids': [['c0','c1','c2','c3']]}
        hits = s.search('common phrase', k=2, procedure_ids=['P1','P2'],
                        hybrid=True, parent=False, rerank=False)
        self.assertEqual({h['procedure_id'] for h in hits}, {'P1','P2'})


if __name__ == '__main__':
    unittest.main()
