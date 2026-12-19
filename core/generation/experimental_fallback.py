"""Optional source-window fallback for experimental C. No app defaults use it."""

import math
import re

from core.generation.answer import document_names, select_source_answer
from core.generation.experimental_grounded import _abstain, combine_ab


_STOP = set("""a an the of to in on at for from with by and or as is are be been being
    what which who how when where why can may must shall should do does did
    this that these those it its their they any each all required requirement
    requirements stated specified apply applies use used need needed""".split())
_ALIASES = {
    'permitted': 'allow', 'allowed': 'allow', 'permissible': 'allow',
    'permission': 'allow', 'nationals': 'nationality',
    'authorisation': 'authorization', 'authorised': 'authorized',
    'percentage': 'percent', 'percentages': 'percent',
}


def _source(text):
    text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', str(text))
    return re.sub(r'\s+', ' ', text).strip()


def _terms(text):
    text = re.sub(r'(?<=\w)[-‐‑–](?=\w)', '', str(text).casefold())
    result = set()
    for word in re.findall(r'[a-z]+\d*|\d+', text):
        if word in _STOP:
            continue
        word = _ALIASES.get(word, word)
        if len(word) > 5 and word.endswith('ies'):
            word = word[:-3] + 'y'
        elif len(word) > 5 and word.endswith('ing'):
            word = word[:-3]
        elif len(word) > 4 and word.endswith('s'):
            word = word[:-1]
        result.add(word)
    return result


def source_windows(question, hits, names, limit=3):
    """Rank bounded, attributable source sentences and table rows."""
    query = _terms(question)
    if len(query) < 2:
        return []
    pages = []
    for hit in hits[:5]:
        raw = str(hit.get('context') or hit.get('text') or '')
        text = _source(raw)
        if text:
            pages.append((hit, raw, text, _terms(text)))
    if not pages:
        return []
    weights = {term: 1 + math.log((len(pages) + 1) /
               (1 + sum(term in p[3] for p in pages))) for term in query}
    total = sum(weights.values())
    phrase_words = [w for w in re.findall(r'[a-z]+', question.casefold()) if w not in _STOP]
    phrases = {' '.join(phrase_words[i:i + n]): n
               for n in (2, 3) for i in range(len(phrase_words) - n + 1)}
    found = []
    for rank, (hit, raw, text, _) in enumerate(pages):
        # Sentence boundaries preserve the original source wording. Start
        # positions after explicit subject markers recover text after headings.
        spans = list(re.finditer(r'[^.!?]+[.!?](?=\s|$)', text))
        candidates = [m.group().strip() for m in spans]
        for m in re.finditer(r'\b(?:The|A|An|No|Only|If|In|Each|All|Tenderers|EDA)\s+', text):
            tail = text[m.start():m.start() + 850]
            end = re.search(r'[.!?](?=\s|$)', tail)
            if end:
                candidates.append(tail[:end.end()])
        # Preserve short table rows and numbered footnotes across PDF lines.
        lines = [_source(line) for line in raw.splitlines() if line.strip()]
        for i, line in enumerate(lines):
            if len(line) <= 350 and re.search(r'\d+\s*[-–]\s*\d+', line):
                candidates.append(line)
            if re.match(r'^\d+\s+[A-Z]', line):
                tail = _source(' '.join(lines[i:i + 5]))
                end = re.search(r'[.!?](?=\s|$)', tail)
                if end:
                    candidates.append(tail[:end.end()])
        # Numbered requirements and footnotes often omit final punctuation.
        # Keep their boundaries instead of joining adjacent requirements.
        markers = list(re.finditer(r'(?m)^\s*(?:\d+(?:\.\d+){2,}\s+[A-Z]\s+|\d+\s+[A-Z][a-z])', raw))
        for i, marker in enumerate(markers):
            end = markers[i + 1].start() if i + 1 < len(markers) else len(raw)
            block = _source(raw[marker.start():end])
            if 15 <= len(block) <= 850:
                candidates.append(block)
        for quote in candidates:
            if not 15 <= len(quote) <= 850 or quote not in text:
                continue
            terms = _terms(quote)
            matched = query & terms
            if len(matched) < 2:
                continue
            coverage = sum(weights[t] for t in matched) / total
            row_range = bool(re.search(r'\b\d+\s*[-–]\s*\d+\b', quote))
            flat = ' '.join(re.findall(r'[a-z]+', quote.casefold()))
            phrase_hits = [n for phrase, n in phrases.items() if phrase in flat]
            if coverage < (0.20 if row_range and phrase_hits else 0.60):
                continue
            phrase_score = sum(0.12 if n == 3 else 0.05 for n in phrase_hits)
            score = coverage + min(0.35, phrase_score) - rank * 0.015
            if row_range:
                score += 0.50 if phrase_hits else 0.03
                if len(re.findall(r'\b\d+\s*[-–]\s*\d+\b', quote)) > 1:
                    score -= 0.35
            if re.match(r'\s*(?:how|what)\b', question, re.I) and re.search(
                    r'\b(?:shall|must|should|cannot|only|not|required)\b', quote, re.I):
                score += 0.04
            score -= max(0, len(quote) - 250) / 6000
            found.append((score, hit, quote))
    result, seen = [], set()
    for score, hit, quote in sorted(found, key=lambda x: x[0], reverse=True):
        key = (hit['document_id'], int(hit['page']), quote)
        if key in seen:
            continue
        # Suppress overlapping variants of the same passage.
        if any(p['page'] == int(hit['page']) and p['document'] ==
               names.get(hit['document_id'], hit['document_id'][:12]) and
               (quote in p['text'] or p['text'] in quote) for p in result):
            continue
        seen.add(key)
        result.append({'document': names.get(hit['document_id'], hit['document_id'][:12]),
                       'page': int(hit['page']), 'text': quote, 'score': score})
        if len(result) == limit:
            break
    return result


def generate_c_plus(model, question, hits, a, b, names=None):
    """Keep C when accepted; otherwise select a grounded source window."""
    prior = combine_ab(a, b)
    if not prior.get('insufficient', True) and not prior.get('unsupported', True):
        return prior
    names = document_names() if names is None else names
    candidates = source_windows(question, hits, names)
    if not candidates:
        return _abstain('No sufficiently relevant source window.')
    try:
        raw, selected = select_source_answer(model, question, candidates)
    except (RuntimeError, ValueError, OSError):
        return _abstain('Source selection failed.')
    if not selected:
        return _abstain('No source window selected.', raw)
    citations = [(selected['document'], selected['page'])]
    excerpt = {k: selected[k] for k in ('document', 'page', 'text')}
    return {'answer': selected['text'], 'citations': citations, 'valid_citations': citations,
            'invalid_citations': [], 'uncertainty': 'Verbatim source window. Review the cited page.',
            'insufficient': False, 'unsupported': False, 'source_excerpts': [excerpt],
            'candidate_passages': [], 'answer_mode': 'experimental_window_selection',
            'combination_mode': 'window_fallback', 'raw': raw}
