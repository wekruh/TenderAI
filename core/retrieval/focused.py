"""Experimental page ranking using query terms and explicit criterion codes."""
import re


def scoped_query(query, procedure_ids):
    """Remove already-filtered procedure identifiers from ranking text only.

    Keep identifiers that are part of a longer identifier, and retain the
    original query when removing scope leaves no useful search terms.
    """
    if not procedure_ids:
        return query
    ids = sorted({str(pid).strip() for pid in procedure_ids if pid and str(pid).strip()},
                 key=len, reverse=True)
    if not ids:
        return query
    pattern = r'(?<![\w/.-])(?:' + '|'.join(re.escape(pid) for pid in ids) + r')(?![\w/-]|\.(?=\w))'
    cleaned = re.sub(pattern, ' ', query, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    words = set(re.findall(r'\w+', cleaned.casefold()))
    if not words.difference({'what', 'which', 'is', 'are', 'the', 'of', 'and', 'for',
                             'does', 'do', 'in', 'to', 'compare', 'a', 'an'}):
        return query
    return cleaned


def page_tokens(text):
    # PDF extraction often splits words at line breaks.
    text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', str(text))
    return re.findall(r'\w+', text.casefold())


def criterion_codes(query):
    return {s.casefold() for s in re.findall(r'\b[A-Za-z]{1,3}\d{1,3}\b', query)}


def focused_candidates(rows, pages, candidates, query, limit=30):
    """Fuse page BM25 with the existing ranking within the supplied scope.

    Pages and rows must already be restricted to the authorized procedure scope.
    Return existing chunk rows so the usual citation and scope checks still apply.
    """
    from rank_bm25 import BM25Okapi

    representative = {}
    for row in list(candidates) + list(rows):
        key = (row['document_id'], int(row['page']))
        if key in pages:
            representative.setdefault(key, row)
    keys = list(representative)
    if not keys:
        return []
    tokenized = [page_tokens(pages[key]) for key in keys]
    token_sets = {key: set(tokens) for key, tokens in zip(keys, tokenized)}
    query_tokens = page_tokens(query)
    if not query_tokens:
        return list(candidates)[:limit]
    values = BM25Okapi(tokenized).get_scores(query_tokens)
    lexical = sorted(range(len(keys)), key=lambda i: values[i], reverse=True)
    query_set = set(query_tokens)
    lexical = [i for i in lexical if query_set & token_sets[keys[i]]]
    old_rank = {}
    for row in candidates:
        key = (row['document_id'], int(row['page']))
        if key in representative and key not in old_rank:
            old_rank[key] = len(old_rank) + 1
    lexical_rank = {keys[i]: rank for rank, i in enumerate(lexical, 1)}
    codes = criterion_codes(query)
    def score(key):
        fusion = sum(1 / (20 + rank[key]) for rank in (old_rank, lexical_rank) if key in rank)
        # Explicit codes are useful when a question names a criterion.
        matches = len(codes.intersection(token_sets[key])) if codes else 0
        return fusion + (0.06 * matches if key in lexical_rank else 0)
    ordered = sorted(keys, key=score, reverse=True)
    return [representative[key] for key in ordered[:limit] if key in old_rank or key in lexical_rank]


def focused_context(text, query, max_chars=3500):
    """Keep the relevant passage near the start of the model's page context."""
    text = str(text)
    if len(text) <= max_chars:
        return text
    codes = criterion_codes(query)
    query_terms = set(page_tokens(query))
    windows = range(0, len(text), 500)
    def score(start):
        terms = set(page_tokens(text[start:start + 1400]))
        return 4 * len(codes & terms) + len(query_terms & terms)
    best = max(windows, key=score)
    if codes:
        match = next((m for m in re.finditer(r'\w+', text[best:best + 1400])
                      if m.group().casefold() in codes), None)
        if match:
            return text[max(0, best + match.start() - 300):][:max_chars]
    start = best
    return text[start:start + max_chars]
