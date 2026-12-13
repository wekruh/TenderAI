"""RAG comparisons required by the brief, on the EVAL-001 cases.

Retrieval (page level, unique pages in rank order):
  chunking         fixed vs section, dense only
  advanced RAG     dense baseline vs + hybrid (BM25 + RRF) vs + parent-page context
  reranking        hybrid + parent, before vs after the cross-encoder
  combined         section chunking with the full pipeline
Generation (optional, needs the local model): baseline vs advanced prompt on the
full pipeline's top pages; correctness is a token-overlap heuristic over the
case's answer points, so predictions are saved for manual review.
"""
import json
import re
import time

from core.evaluation.cases import source_documents

CONFIGS = [
    # name, chunking strategy, hybrid (BM25 + RRF), parent-page context, cross-encoder rerank
    ('dense_fixed', 'fixed', False, False, False),
    ('dense_section', 'section', False, False, False),
    ('hybrid_fixed', 'fixed', True, False, False),
    ('hybrid_parent_fixed', 'fixed', True, True, False),
    ('hybrid_parent_rerank_fixed', 'fixed', True, True, True),
    ('hybrid_parent_rerank_section', 'section', True, True, True),
]
# Same as two of the above, restricted to the procedure(s) the question names (RAG-004 scope filter).
SCOPED_CONFIGS = [
    ('hybrid_parent_fixed_scoped', 'fixed', True, True, False),
    ('hybrid_parent_rerank_fixed_scoped', 'fixed', True, True, True),
]
COMPARISONS = [
    ('Chunking (dense only)', ['dense_fixed', 'dense_section']),
    ('Advanced RAG vs baseline', ['dense_fixed', 'hybrid_fixed', 'hybrid_parent_fixed']),
    ('Reranking before / after', ['hybrid_parent_fixed', 'hybrid_parent_rerank_fixed']),
    ('Chunking (full pipeline)', ['hybrid_parent_rerank_fixed', 'hybrid_parent_rerank_section']),
    ('Scope filter (procedure named in the question)', ['hybrid_parent_fixed', 'hybrid_parent_fixed_scoped',
                                                         'hybrid_parent_rerank_fixed', 'hybrid_parent_rerank_fixed_scoped']),
]
CONFIG_BY_NAME = {c[0]: c for c in CONFIGS + SCOPED_CONFIGS}
KS = (1, 3, 5)
MAX_DOCUMENT_TEXT_WORDS = 25


def truncate_document_text(text, max_words=MAX_DOCUMENT_TEXT_WORDS):
    """Keep a short excerpt from copied source text in shareable experiment output."""
    words = str(text).split()
    if len(words) <= max_words:
        return str(text)
    return ' '.join(words[:max_words]) + '…'


def sanitize_result_value(value, key=None):
    """Truncate copied excerpts while leaving generated answers and other text intact."""
    if isinstance(value, dict):
        return {k: sanitize_result_value(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_result_value(item, key) for item in value]
    if isinstance(value, str) and key == 'raw':
        start = value.find('{')
        if start >= 0:
            try:
                decoded, end = json.JSONDecoder().raw_decode(value[start:])
            except json.JSONDecodeError:
                pass
            else:
                safe = json.dumps(sanitize_result_value(decoded), ensure_ascii=False)
                return value[:start] + safe + value[start + end:]
    if isinstance(value, str) and key in {
        'text', 'snippet', 'evidence', 'evidence_text', 'evidence_snippet', 'citation_text', 'quote', 'excerpt'
    }:
        return truncate_document_text(value)
    return value


def retrieval_cases(cases):
    """Cases with page evidence; gold = {(document sha256, page)}."""
    docs = source_documents()
    out = []
    for c in cases:
        gold = {(docs[e['document']]['sha256'], e['page']) for e in c.get('evidence', []) if e['document'] in docs}
        if gold and c['category'] != 'insufficient':
            out.append({**c, 'gold': gold})
    return out


def generation_cases(cases):
    """Document questions plus insufficient-evidence questions answerable from the corpus side."""
    docs = source_documents()
    out = []
    for c in cases:
        if 'document' in c['sources'] or c['category'] == 'insufficient':
            gold = {(docs[e['document']]['sha256'], e['page']) for e in c.get('evidence', []) if e['document'] in docs}
            out.append({**c, 'gold': gold})
    return out


def unique_pages(hits):
    seen, pages = set(), []
    for h in hits:
        key = (h['document_id'], int(h['page']))
        if key not in seen:
            seen.add(key)
            pages.append(key)
    return pages


def score_ranking(pages, gold, ks=KS):
    first = next((i + 1 for i, p in enumerate(pages) if p in gold), None)
    out = {f'recall@{k}': len(gold & set(pages[:k])) / len(gold) for k in ks}
    out['hit@1'] = float(bool(pages[:1]) and pages[0] in gold)
    out['mrr@5'] = 1 / first if first and first <= max(ks) else 0.0
    return out


def search_config(search, query, name, k, procedure_refs=None):
    """Run one named configuration; scoped configurations pass the question's procedure references."""
    _, strategy, hybrid, parent, rerank = CONFIG_BY_NAME[name]
    kwargs = {'k': k, 'strategy': strategy, 'hybrid': hybrid, 'parent': parent, 'rerank': rerank}
    if name.endswith('_scoped'):
        kwargs['procedure_ids'] = list(procedure_refs or [])
    return search.search(query, **kwargs)


def _score(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return round(value, 4) if value == value and value not in (float('inf'), float('-inf')) else None


def run_retrieval(search, cases, k=max(KS), pool=15, scope=False):
    """search: object with .search(query, k, strategy, hybrid, parent, rerank[, procedure_ids]) -> hits.

    Per case it also records the top hits' fusion and cross-encoder scores, and per configuration how many
    reranked hits had no finite cross-encoder score, so a NaN problem cannot pass unnoticed.
    """
    per_case, summary = [], {}
    for name, strategy, hybrid, parent, rerank in CONFIGS + (SCOPED_CONFIGS if scope else []):
        rows, seconds, nonfinite, reranked = [], 0.0, 0, 0
        for c in cases:
            start = time.time()
            hits = search_config(search, c['question'], name, pool, c.get('procedure_refs'))
            seconds += time.time() - start
            if rerank:
                reranked += len(hits)
                nonfinite += sum(1 for h in hits if 'rerank_score' in h and _score(h['rerank_score']) is None)
            pages = unique_pages(hits)[:k]
            s = score_ranking(pages, c['gold'])
            rows.append(s)
            per_case.append({'config': name, 'id': c['id'], 'category': c['category'], 'difficulty': c['difficulty'],
                             'pages': [[d[:12], p] for d, p in pages], 'gold': [[d[:12], p] for d, p in sorted(c['gold'])],
                             'top_hits': [[h['document_id'][:12], int(h['page']), _score(h.get('retrieval_score')),
                                           _score(h.get('rerank_score'))] for h in hits[:5]], **s})
        n = len(rows) or 1
        summary[name] = {m: round(sum(r[m] for r in rows) / n, 4) for m in rows[0]} if rows else {}
        summary[name]['seconds_per_query'] = round(seconds / n, 3)
        summary[name]['n'] = len(rows)
        if rerank:
            summary[name]['rerank_hits'] = reranked
            summary[name]['rerank_nonfinite'] = nonfinite
    return summary, per_case


def _tokens(text):
    text = re.sub(r'(?<=\d)[,.\s](?=\d{3}\b)', '', str(text).lower())
    return {t for t in re.findall(r'[a-z0-9çğıöşü]+', text) if len(t) > 2 or t.isdigit()}


def point_covered(point, answer, threshold=0.6):
    want = _tokens(point)
    return bool(want) and len(want & _tokens(answer)) / len(want) >= threshold


def score_answer(case, parsed, names_by_sha):
    """Heuristic scores for one generated answer (save predictions for manual review)."""
    points = case.get('answer_points') or []
    covered = sum(point_covered(p, parsed['answer']) for p in points)
    gold_named = {(names_by_sha.get(d, d[:12]).lower(), p) for d, p in case['gold']}
    cited_gold = any(bool(d) and (d.lower(), p) in gold_named for d, p in parsed['valid_citations'])
    insufficient_case = case['category'] == 'insufficient'
    return {
        'answer_point_coverage': covered / len(points) if points and not insufficient_case else None,
        'cites_gold_page': cited_gold if case['gold'] else None,
        'has_unsupported_citation': bool(parsed['invalid_citations']),
        'insufficient_correct': parsed['insufficient'] if insufficient_case else (not parsed['insufficient']),
        'json_valid': parsed['json_valid'],
        # answer hidden by the support check (numbers / names not found on a cited page), as the app would do
        'hidden_by_support_check': parsed['unsupported'] if 'unsupported' in parsed else None,
    }


def aggregate_generation(rows):
    def mean(key):
        vals = [r[key] for r in rows if r[key] is not None]
        return round(sum(vals) / len(vals), 4) if vals else None
    return {'n': len(rows), 'answer_point_coverage': mean('answer_point_coverage'), 'cites_gold_page': mean('cites_gold_page'),
            'unsupported_citation_rate': mean('has_unsupported_citation'), 'insufficient_handling': mean('insufficient_correct'),
            'json_valid': mean('json_valid'), 'hidden_by_support_check': mean('hidden_by_support_check')}


def markdown(retrieval, generation=None, meta=None):
    lines = ['# RAG experiment results', '']
    if meta:
        lines += [f'- {k}: {v}' for k, v in meta.items()] + ['']
    metrics = ['recall@1', 'recall@3', 'recall@5', 'mrr@5', 'seconds_per_query']
    for title, names in COMPARISONS:
        if not all(name in retrieval for name in names):
            continue
        lines += [f'## {title}', '', '| Config | ' + ' | '.join(metrics) + ' |', '|---|' + '---:|' * len(metrics)]
        for name in names:
            s = retrieval.get(name, {})
            lines.append(f'| {name} | ' + ' | '.join('–' if s.get(m) is None else f'{s[m]:.3f}' for m in metrics) + ' |')
        lines.append('')
    rerank_rows = [(n, s) for n, s in retrieval.items() if 'rerank_hits' in s]
    if rerank_rows:
        lines += ['## Cross-encoder scores', '', '| Config | reranked hits | non-finite scores |', '|---|---:|---:|']
        lines += [f"| {n} | {s['rerank_hits']} | {s['rerank_nonfinite']} |" for n, s in rerank_rows] + ['']
    if generation:
        gm = ['answer_point_coverage', 'cites_gold_page', 'unsupported_citation_rate', 'insufficient_handling', 'json_valid',
              'hidden_by_support_check']
        lines += ['## Prompt configurations (retrieval config · prompt, top pages)', '', '| Config · prompt | n | ' + ' | '.join(gm) + ' |', '|---|---:|' + '---:|' * len(gm)]
        for name, s in generation.items():
            lines.append(f'| {name} | {s["n"]} | ' + ' | '.join('–' if s.get(m) is None else f'{s[m]:.3f}' for m in gm) + ' |')
        lines += ['', 'Answer-point coverage is a token-overlap heuristic; check `generation_predictions.jsonl` by hand before reporting.', '']
    return '\n'.join(lines)
