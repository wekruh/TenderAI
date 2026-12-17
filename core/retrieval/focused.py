"""Page ranking using local passages and explicit criterion codes."""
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


_STOP = set('what where when which who how is are the a an of for to must be in and does do '
            'require requirements requirement compare by with its their on at from'.split())


def _stem(word):
    """Light English inflection handling for terms in procurement text."""
    if len(word) > 5 and word.endswith('ies'):
        return word[:-3] + 'y'
    if len(word) > 5 and word.endswith('ing'):
        word = word[:-3]
        if len(word) > 2 and word[-1] == word[-2]:
            word = word[:-1]
    elif len(word) > 4 and word.endswith('ed'):
        word = word[:-2]
        if len(word) > 2 and word[-1] == word[-2]:
            word = word[:-1]
    elif len(word) > 3 and word.endswith('s') and not word.endswith(('ss', 'us', 'is')):
        word = word[:-1]
    return word[:-1] if len(word) > 4 and word.endswith('e') else word


def ranking_terms(query):
    """Normalize English terms and add general question-type vocabulary."""
    raw = page_tokens(query)
    words = set(raw)
    extra = []
    if 'where' in words:
        extra += ['location', 'located', 'zone', 'region', 'country', 'territory', 'within']
    if 'when' in words:
        extra += ['date', 'time', 'period', 'deadline', 'year']
    if 'who' in words:
        extra += ['entity', 'authority', 'responsible', 'tenderer']
    if 'how' in words and 'many' in words:
        extra += ['number', 'quantity', 'minimum', 'maximum']
    if 'turnover' in words:
        extra += ['annual', 'yearly', 'financial']
    if words.intersection({'project', 'projects'}) and words.intersection({'reference', 'references'}):
        extra += ['experience', 'similar', 'completed', 'implemented', 'operational']
    return [_stem(t) for t in raw if t not in _STOP] + [_stem(t) for t in extra]


def scoped_ranking_query(query, procedure_ids):
    """Remove a procedure's leading organization token when already scoped."""
    cleaned = scoped_query(query, procedure_ids)
    aliases = {p.split('/')[0].casefold() for p in (procedure_ids or [])
               if '/' in p and p.split('/')[0].isalpha() and len(p.split('/')[0]) >= 3}
    if not aliases:
        return cleaned
    words = page_tokens(cleaned)
    remaining = [word for word in words if word not in aliases]
    if not set(remaining).difference(_STOP):
        return cleaned
    return ' '.join(remaining)


def comparison_queries(question, procedures):
    """Split explicit comparisons only when every requested procedure is named."""
    if len(procedures) < 2:
        return []
    match = re.match(r'^\s*compare\s+(?:the\s+)?(.+?)\s+of\s+', question, re.I)
    if not match or not all(re.search(r'(?<!\w)' + re.escape(p) + r'(?!\w)', question, re.I)
                            for p in procedures):
        return []
    return [(p, f'What are the {match.group(1).strip()} for {p}?')
            for p in dict.fromkeys(procedures)]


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
    # Rank short overlapping windows so a relevant clause is not diluted by a
    # long page. Each page receives its best window score and keeps its source ID.
    windows, owners = [], []
    for key in keys:
        text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', str(pages[key]))
        words = text.split()
        for start in range(0, max(1, len(words) - 40), 75):
            tokens = [_stem(t) for t in page_tokens(' '.join(words[start:start + 120])) if t not in _STOP]
            windows.append(tokens)
            owners.append(key)
    query_tokens = ranking_terms(query)
    if not query_tokens:
        return list(candidates)[:limit]
    values = BM25Okapi(windows).get_scores(query_tokens)
    scores, code_matches = {}, {}
    codes = criterion_codes(query)
    for key, tokens, value in zip(owners, windows, values):
        if not set(query_tokens).intersection(tokens):
            continue
        scores[key] = max(scores.get(key, float('-inf')), float(value))
        code_matches[key] = max(code_matches.get(key, 0), len(codes.intersection(tokens)))
    old_rank = {}
    for row in candidates:
        key = (row['document_id'], int(row['page']))
        if key in representative and key not in old_rank:
            old_rank[key] = len(old_rank) + 1
    # Prefer an explicitly requested criterion, then the strongest passage.
    # Preserve the dense/hybrid order for ties and retain it as a fallback.
    ordered = sorted(scores, key=lambda key: (code_matches[key], scores[key],
                                              -old_rank.get(key, len(keys))))
    ordered.reverse()
    ordered += [key for key in old_rank if key not in scores]
    return [representative[key] for key in ordered[:limit]]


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
