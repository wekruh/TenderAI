"""Local dense/BM25 retrieval with optional RRF, parent context and cross-encoder."""
import pathlib
import re
import sys
import logging
import math

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from database.store import connect
from core.retrieval.focused import comparison_queries, scoped_query, scoped_ranking_query

MODEL = 'sentence-transformers/all-MiniLM-L6-v2'
RERANK = 'cross-encoder/ms-marco-MiniLM-L-6-v2'
# 'replace': the cross-encoder order replaces the search order (default; recorded experiments use it).
# 'fuse': reciprocal rank fusion (k=60, equal weights) of the search rank and the cross-encoder rank.
RERANK_MODES = ('replace', 'fuse')
FUSION_K = 60
logger = logging.getLogger(__name__)


def tokens(s):
    return re.findall(r'\w+', s.lower())


class SearchResults(list):
    """List-compatible hits with scope diagnostics, including for empty searches."""

    def __init__(self, *args, scope_unknown_documents_skipped=0, scope=None,
                 rerank_warning=None, pre_rerank=None):
        super().__init__(*args)
        self.scope_unknown_documents_skipped = scope_unknown_documents_skipped
        self.scope = scope or {}
        self.rerank_warning = rerank_warning
        self.pre_rerank = pre_rerank


def _fuse(candidates, scored):
    """Reciprocal rank fusion of the first-stage rank and the cross-encoder rank.

    `candidates` is in first-stage order; `scored` holds the rows with finite cross-encoder
    scores. Rows without a valid score keep only their first-stage term, so they are never
    dropped. Returns rows sorted by fused score (stable on ties, i.e. first-stage order).
    """
    reranker_rank = {row['id']: rank for rank, row in enumerate(
        sorted(scored, key=lambda row: row['rerank_score'], reverse=True), 1)}
    for search_rank, row in enumerate(candidates, 1):
        fused = 1 / (FUSION_K + search_rank)
        if row['id'] in reranker_rank:
            fused += 1 / (FUSION_K + reranker_rank[row['id']])
        row['fused_score'] = fused
    return sorted(candidates, key=lambda row: row['fused_score'], reverse=True)


def _select_candidates(candidates, k, parent, procedure_ids):
    """Apply the shared procedure balance and parent de-duplication rules."""
    ordered = list(candidates)
    if procedure_ids and len(procedure_ids) > 1 and k > 0:
        reserve = math.ceil(k / len(procedure_ids))
        selected_ids = set()
        balanced = []
        for pid in procedure_ids:
            parent_ids, count = set(), 0
            for row in ordered:
                parent_key = (row['document_id'], row['parent_id'])
                if row['procedure_id'] == pid and row['id'] not in selected_ids and parent_key not in parent_ids:
                    balanced.append(row)
                    selected_ids.add(row['id'])
                    parent_ids.add(parent_key)
                    count += 1
                    if count >= reserve:
                        break
        ordered = balanced + [row for row in ordered if row['id'] not in selected_ids]
    selected, seen = [], set()
    for row in ordered:
        if parent and row['parent_id'] in seen:
            continue
        seen.add(row['parent_id'])
        selected.append(row)
        if len(selected) >= k:
            break
    return selected


class Search:
    def __init__(self):
        import chromadb
        from sentence_transformers import SentenceTransformer

        self.db = connect()
        self.client = chromadb.PersistentClient(path=str(ROOT / 'data/processed/chroma'))
        self.embed = SentenceTransformer(MODEL)
        self.col = self.client.get_or_create_collection('tender_chunks', metadata={'hnsw:space': 'cosine'})

    def index(self, strategy='fixed'):
        """Upsert chunks with document scope metadata; old collections remain readable."""
        rows = self.db.execute(
            'select c.*,d.procedure_id,d.lot_id,d.version from chunks c '
            'left join documents d on d.id=c.document_id where c.strategy=?', (strategy,)
        ).fetchall()
        for start in range(0, len(rows), 64):
            batch = rows[start:start + 64]
            texts = [r['text'] for r in batch]
            vectors = self.embed.encode(texts, normalize_embeddings=True).tolist()
            metadata = []
            for r in batch:
                item = {'document_id': r['document_id'], 'page': r['page'],
                        'strategy': strategy, 'parent_id': r['parent_id']}
                for key in ('procedure_id', 'lot_id', 'version'):
                    if r[key] is not None:
                        item[key] = r[key]
                metadata.append(item)
            self.col.upsert(ids=[r['id'] for r in batch], documents=texts,
                            embeddings=vectors, metadatas=metadata)
        return len(rows)

    def _scope_documents(self, procedure_ids, lot, version, document_id):
        """Return documents matching the requested dimensions and count relevant unknowns."""
        rows = self.db.execute('select id,procedure_id,lot_id,version from documents').fetchall()
        eligible, unknown = set(), set()
        filters = []
        if procedure_ids is not None:
            filters.append(('procedure_id', set(procedure_ids)))
        if lot is not None:
            filters.append(('lot_id', lot))
        if version is not None:
            filters.append(('version', version))
        for row in rows:
            d = dict(row)
            if document_id and d['id'] != document_id:
                continue
            mismatch = False
            missing = False
            for key, expected in filters:
                actual = d.get(key)
                if actual is None or not str(actual).strip():
                    missing = True
                elif isinstance(expected, set):
                    mismatch = actual not in expected
                elif actual != expected:
                    mismatch = True
            if mismatch:
                continue
            if missing:
                unknown.add(d['id'])
                continue
            eligible.add(d['id'])
        return eligible, len(unknown)

    def search_comparison(self, query, procedure_ids, k=5, **kwargs):
        """Search each named procedure separately and interleave its ranked pages."""
        procedures = list(dict.fromkeys(procedure_ids or []))
        queries = comparison_queries(query, procedures)
        if not queries:
            raise ValueError('An explicit comparison with known procedures is required')
        scope = {'procedure_ids': procedures, 'lot': kwargs.get('lot'), 'version': kwargs.get('version')}
        result = SearchResults(scope=scope)
        if k <= 0:
            return result
        kwargs.setdefault('focus', True)
        groups = []
        for procedure, subquery in queries:
            hits = self.search(subquery, procedure_ids=[procedure], k=k, **kwargs)
            groups.append(hits)
            result.scope_unknown_documents_skipped = max(
                result.scope_unknown_documents_skipped, hits.scope_unknown_documents_skipped)
            if hits.rerank_warning:
                result.rerank_warning = hits.rerank_warning
        seen = set()
        for rank in range(k):
            for hits in groups:
                if rank >= len(hits):
                    continue
                hit = hits[rank]
                key = (hit['document_id'], int(hit['page']))
                if key not in seen:
                    result.append(hit)
                    seen.add(key)
                    if len(result) >= k:
                        return result
        return result

    def search(self, query, k=5, strategy='fixed', hybrid=True, parent=True,
               rerank=True, document_id=None, procedure_ids=None,
               procedure_id=None, lot=None, version=None, focus=False, rerank_mode='replace'):
        if rerank_mode not in RERANK_MODES:
            raise ValueError(f"Unknown rerank_mode {rerank_mode!r}; use 'replace' or 'fuse'.")
        # Singular alias is convenient for callers; explicit empty list means no procedures.
        if procedure_ids is None and procedure_id is not None:
            procedure_ids = [procedure_id]
        elif procedure_ids is not None:
            procedure_ids = list(procedure_ids)
        if focus and parent and procedure_ids and comparison_queries(query, procedure_ids):
            return self.search_comparison(query, procedure_ids, k=k, strategy=strategy,
                                          hybrid=hybrid, parent=parent, rerank=rerank,
                                          rerank_mode=rerank_mode, document_id=document_id,
                                          lot=lot, version=version, focus=focus)
        active = procedure_ids is not None or lot is not None or version is not None
        scope = {'procedure_ids': procedure_ids, 'lot': lot, 'version': version}
        # Scope remains a hard SQL/Chroma filter. Only ranking uses the
        # cleaned text; callers retain the original question for generation.
        ranking_query = (scoped_ranking_query(query, procedure_ids) if focus
                         else scoped_query(query, procedure_ids))

        sql = ('select c.*,d.procedure_id,d.lot_id,d.version from chunks c '
               'left join documents d on d.id=c.document_id where c.strategy=?')
        params = [strategy]
        if document_id:
            sql += ' and c.document_id=?'; params.append(document_id)
        unknown = 0
        if active:
            eligible, unknown = self._scope_documents(procedure_ids, lot, version, document_id)
            if not eligible:
                return SearchResults(scope_unknown_documents_skipped=unknown, scope=scope)
        rows = [dict(r) for r in self.db.execute(sql, params).fetchall()]
        if active:
            rows = [r for r in rows if r['document_id'] in eligible]
        lookup = {r['id']: r for r in rows}
        if not rows:
            return SearchResults(scope_unknown_documents_skipped=unknown, scope=scope)

        # SQL allow-list is authoritative for both legacy and current Chroma indexes.
        # Chroma's metadata filter narrows dense work; the post-query lookup is a second guard.
        where = {'strategy': {'$eq': strategy}}
        if document_id:
            where = {'$and': [where, {'document_id': {'$eq': document_id}}]}
        elif active:
            where = {'$and': [where, {'document_id': {'$in': sorted(eligible)}}]}
        indexed_count = self.col.count()
        if indexed_count:
            query_vector = self.embed.encode([ranking_query], normalize_embeddings=True)
            if hasattr(query_vector, 'tolist'):
                query_vector = query_vector.tolist()
            dense = self.col.query(query_embeddings=query_vector,
                                   n_results=min(30, indexed_count), where=where)
            ids = [ident for ident in dense['ids'][0] if ident in lookup]
        else:
            ids = []
        scores = {ident: 1 / (60 + i + 1) for i, ident in enumerate(ids)}
        if hybrid:
            from rank_bm25 import BM25Okapi
            bm = BM25Okapi([tokens(r['text']) for r in rows])
            values = bm.get_scores(tokens(ranking_query))
            order = sorted(range(len(rows)), key=lambda i: values[i], reverse=True)[:30]
            for rank, i in enumerate(order):
                if values[i] > 0:
                    ident = rows[i]['id']
                    scores[ident] = scores.get(ident, 0) + 1 / (61 + rank)
        candidates = [lookup[ident] for ident in sorted(scores, key=scores.get, reverse=True)[:30]]
        if focus and parent:
            from core.retrieval.focused import focused_candidates
            doc_ids = sorted({r['document_id'] for r in rows})
            pages = {}
            for doc_id in doc_ids:
                for page in self.db.execute('select page,text from pages where document_id=?', (doc_id,)):
                    pages[(doc_id, int(page['page']))] = page['text']
            candidates = focused_candidates(rows, pages, candidates, ranking_query)
        for row in candidates:
            row['retrieval_score'] = scores.get(row['id'], 0.0)
        rerank_warning = None
        pre_rerank = None
        if rerank:
            pre_rerank = [
                {'document_id': row['document_id'], 'page': row['page'],
                 'retrieval_score': row['retrieval_score']}
                for row in _select_candidates(candidates, k, parent, procedure_ids)
            ]
        if rerank and candidates:
            if getattr(self, '_cross', None) is None:
                from sentence_transformers import CrossEncoder
                # The pair length limit is the CrossEncoder's own (512 tokens for this model).
                self._cross = CrossEncoder(RERANK)
            pairs = [(ranking_query, row['text']) for row in candidates]
            try:
                values = self._cross.predict(pairs, batch_size=8)
            except TypeError:  # small test doubles without batch_size
                values = self._cross.predict(pairs)
            # Some macOS ARM CPU builds can return NaN from float32 BERT linear
            # projections even when inputs and weights are finite. Retry once in
            # float64 only on this failure path; normal machines retain float32.
            if any(not math.isfinite(float(v)) for v in values):
                model = getattr(self._cross, 'model', None)
                promote = getattr(model, 'double', None)
                if callable(promote):
                    promote()
                    values = self._cross.predict(pairs, batch_size=8)
            scored, invalid = [], []
            for index, row in enumerate(candidates):
                try:
                    value = float(values[index])
                except (IndexError, TypeError, ValueError, OverflowError):
                    value = float('nan')
                if math.isfinite(value):
                    row['rerank_score'] = value
                    scored.append(row)
                else:
                    row['rerank_score'] = None
                    invalid.append(row)
            if len(invalid):
                if rerank_mode == 'fuse':
                    rerank_warning = (
                        f"The reranker returned invalid scores for {len(invalid)} chunks; "
                        "these chunks keep only their search rank in the fused order."
                    )
                else:
                    rerank_warning = (
                        f"The reranker returned invalid scores for {len(invalid)} chunks; "
                        "these chunks retain their search order after results with valid scores."
                    )
                logger.warning(rerank_warning)
            if rerank_mode == 'fuse':
                candidates = _fuse(candidates, scored)
            else:
                scored.sort(key=lambda row: row['rerank_score'], reverse=True)
                # Python's sort is stable, so invalid-score candidates retain their pre-rerank order.
                candidates = scored + invalid
        result = SearchResults(scope_unknown_documents_skipped=unknown, scope=scope,
                               rerank_warning=rerank_warning, pre_rerank=pre_rerank)
        selected = _select_candidates(candidates, k, parent, procedure_ids)
        for row in selected:
            if parent:
                page = self.db.execute('select text from pages where document_id=? and page=?',
                                       (row['document_id'], row['page'])).fetchone()
                row['context'] = (page['text'] if page else row['text'])[:3500]
                if focus:
                    from core.retrieval.focused import focused_context
                    row['context'] = focused_context(page['text'] if page else row['text'], ranking_query)
            else:
                row['context'] = row['text']
            result.append(row)
        return result


if __name__ == '__main__':
    import json
    s = Search(); print('indexed', s.index()); print(json.dumps(s.search('What is the minimum annual turnover?'), ensure_ascii=False, indent=2))
