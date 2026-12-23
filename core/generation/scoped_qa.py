"""Experimental per-procedure comparison for the QA adapter."""
import re

from core.generation.answer import evidence_block, parse_answer, validate_evidence
from core.retrieval.focused import focused_context
from finetune.qa_data import SYSTEM


def comparison_queries(question, procedures):
    """Return independent questions for an explicit comparison of known procedures."""
    if len(procedures) < 2:
        return []
    match = re.match(r'^\s*compare\s+(?:the\s+)?(.+?)\s+of\s+', question, re.I)
    if not match or not all(re.search(r'(?<!\w)' + re.escape(p) + r'(?!\w)', question, re.I) for p in procedures):
        return []
    criterion = match.group(1).strip()
    return [(p, f'What are the {criterion} for {p}?') for p in dict.fromkeys(procedures)]


def named_comparison_procedures(question, available):
    """Find explicitly named procedures in their order in the question."""
    found = []
    for procedure in available:
        if not procedure:
            continue
        match = re.search(r'(?<![\w/])' + re.escape(procedure) + r'(?![\w/])', question, re.I)
        if match:
            found.append((match.start(), procedure))
    procedures = [procedure for _, procedure in sorted(found)]
    return procedures if comparison_queries(question, procedures) else []


def answer_comparison(model, search, question, procedures, names):
    queries = comparison_queries(question, procedures)
    if not queries:
        raise ValueError('An explicit comparison with known procedures is required')
    parts = []
    for procedure, query in queries:
        hits = comparison_passages(search, procedure, query, limit=2)
        # Short passages reduce distraction from unrelated criteria on the same page.
        compact = [dict(h, context=focused_context(h['context'], query, max_chars=1100)) for h in hits]
        messages = [{'role': 'system', 'content': SYSTEM},
                    {'role': 'user', 'content': f'Question: {query}\n\nEvidence:\n'
                     + (evidence_block(compact, names, max_chars=1100) or '(no evidence supplied)')}]
        raw = model.chat(messages, adapter=True, max_new_tokens=180)
        parsed = parse_answer(raw, 'advanced')
        valid, invalid, passages, reason = validate_evidence(parsed, query, compact, names)
        original = None
        mode = 'adapter'
        if compact and (parsed['insufficient'] or not parsed['json_valid'] or reason):
            original = raw
            fallback = model.chat(messages, adapter=False, max_new_tokens=180)
            candidate = parse_answer(fallback, 'advanced')
            good, bad, candidate_passages, candidate_reason = validate_evidence(candidate, query, compact, names)
            if candidate['json_valid'] and not candidate['insufficient'] and not candidate_reason:
                raw, parsed, valid, invalid = fallback, candidate, good, bad
                passages, reason = candidate_passages, candidate_reason
                mode = 'base_fallback'
        parts.append({'procedure': procedure, 'query': query, 'raw': raw, 'parsed': parsed,
                      'adapter_attempt': original, 'answer_mode': mode, 'review_required': True,
                      'valid_citations': valid, 'invalid_citations': invalid,
                      'support_reason': reason,
                      'candidate_passages': passages[:1] if reason else [],
                      'source_excerpts': [
                          {'document': names.get(h['document_id'], h['document_id']),
                           'page': int(h['page']), 'text': h['context']}
                          for h in compact if (names.get(h['document_id'], h['document_id']), int(h['page'])) in valid
                      ],
                      'retrieved_pages': [(names.get(h['document_id'], h['document_id']), h['page']) for h in compact]})
    return parts


def comparison_passages(search, procedure, query, limit=2):
    """Rank short source windows within one known procedure."""
    from rank_bm25 import BM25Okapi
    from core.retrieval.focused import page_tokens

    rows = search.db.execute(
        'select p.document_id,p.page,p.text from pages p join documents d '
        'on d.id=p.document_id where d.procedure_id=? order by p.document_id,p.page',
        (procedure,)).fetchall()
    windows = []
    for row in rows:
        text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', row['text'])
        text = re.sub(r'\s+', ' ', text).strip()
        for start in range(0, max(1, len(text) - 300), 550):
            excerpt = text[start:start + 1100]
            if excerpt:
                windows.append({'document_id': row['document_id'], 'page': row['page'], 'context': excerpt})
    if not windows:
        return []
    clean = re.sub(re.escape(procedure), '', query, flags=re.I)
    terms = page_tokens(clean)
    if 'turnover' in terms:
        terms += ['turnover', 'annual', 'yearly', 'financial', 'years', 'average']
    if 'project' in terms and ('reference' in terms or 'references' in terms):
        terms += ['project', 'experience', 'similar', 'operational', 'successfully', 'years', 'capacity']
    tokenized = [page_tokens(w['context']) for w in windows]
    scores = BM25Okapi(tokenized).get_scores(terms)
    ranked = sorted(range(len(windows)), key=lambda i: scores[i], reverse=True)
    selected, seen = [], set()
    for i in ranked:
        hit = windows[i]
        key = (hit['document_id'], hit['page'])
        if key not in seen and set(terms).intersection(tokenized[i]):
            selected.append(hit)
            seen.add(key)
            if len(selected) == limit:
                break
    return selected
