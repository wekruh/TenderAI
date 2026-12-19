"""Experimental D: rank attributable windows from the same retrieved pages.

No labels, new retrieval, training or application defaults are used here.
The local selector chooses among verbatim candidates and can abstain.
"""
import math
import re

from core.generation.answer import (_selection_terms, document_names, expand_selected_passage,
                                    select_source_answer)
from core.generation.experimental_fallback import _source
from core.generation.experimental_grounded import _abstain


def _query_terms(question, hits):
    terms = _selection_terms(question) - {'apply', 'stat', 'type', 'kind', 'long'}
    for hit in hits:
        procedure = hit.get('procedure_id')
        if procedure:
            terms -= _selection_terms(procedure)
    return terms


def _intent_bonus(question, text):
    """Small answer-shape signals; these are ranking hints, not evidence."""
    bonus = 0.0
    if re.match(r'\s*(?:how many|how much|how long|what (?:minimum|maximum)|what percentage)', question, re.I):
        if re.search(r'\b(?:\d+(?:[.,]\d+)?|one|two|three|four|five|six|seven|eight|nine|ten)\b', text, re.I):
            bonus += 0.16
    if re.match(r'\s*(?:when|within what)', question, re.I):
        if re.search(r'\b(?:before|after|during|within|until|deadline|months?|days?|years?|upon)\b', text, re.I):
            bonus += 0.14
    if re.match(r'\s*(?:where|which (?:document|court|form))', question, re.I):
        if re.search(r'\b(?:in|at|within|annex|court|located|provided|specified|premises)\b', text, re.I):
            bonus += 0.12
    if re.match(r'\s*(?:is|are|can|may|does|do|must)\b', question, re.I):
        if re.search(r'\b(?:not|no|only|may|must|shall|permitted|allowed|binding)\b', text, re.I):
            bonus += 0.10
    if re.search(r'\b(?:must|shall|required|may|not|only|unless|except)\b', text, re.I):
        bonus += 0.04
    return bonus


def ranked_candidates(question, hits, names=None, limit=12):
    """Rank short contiguous source spans without access to gold answers."""
    names = document_names() if names is None else names
    hits = hits[:5]
    terms = _query_terms(question, hits)
    if not terms or limit <= 0:
        return []
    pages = []
    for rank, hit in enumerate(hits):
        raw = str(hit.get('context') or hit.get('text') or '')
        flat = _source(raw)
        if flat and hit.get('document_id') and hit.get('page') is not None:
            pages.append((rank, hit, raw, flat, _selection_terms(flat)))
    if not pages:
        return []
    # Inverse page frequency favors terms that distinguish the retrieved pages.
    weights = {t: 1 + math.log((len(pages) + 1) / (1 + sum(t in p[4] for p in pages))) for t in sorted(terms)}
    total = sum(weights.values())
    query_words = re.findall(r'[a-z0-9]+', question.casefold())
    phrases = {' '.join(query_words[i:i + 2]) for i in range(len(query_words) - 1)}
    found = []
    for rank, hit, raw, flat, _ in pages:
        sentences = re.split(r'(?<=[.!?;])\s+(?=[A-Z•\uf0b7])', flat)
        spans = list(sentences)
        spans.extend(sentences[i] + ' ' + sentences[i + 1] for i in range(len(sentences) - 1))
        # Extract sentences after headings and preserve adjacent PDF table lines.
        for m in re.finditer(r'\b(?:The|A|An|All|Each|If|Only|No|Tenderers|Upon|In)\s+', flat):
            tail = flat[m.start():m.start() + 850]
            end = re.search(r'[.!?;](?=\s|$)', tail)
            if end:
                spans.append(tail[:end.end()])
        lines = [_source(line) for line in raw.splitlines() if line.strip()]
        for i, line in enumerate(lines):
            if len(line) <= 400 and (re.search(r'\d', line) or line.endswith(':')):
                spans.append(line)
                if i + 1 < len(lines):
                    spans.append(line + ' ' + lines[i + 1])
        for span in spans:
            if not 20 <= len(span) <= 850 or span not in flat:
                continue
            matched = terms & _selection_terms(span)
            if len(matched) < min(2, len(terms)):
                continue
            coverage = sum(weights[t] for t in sorted(matched)) / total
            flat_words = ' '.join(re.findall(r'[a-z0-9]+', span.casefold()))
            phrase = min(0.12, 0.03 * sum(p in flat_words for p in phrases))
            # Length and retrieval rank are weak tie-breakers.
            score = coverage + phrase + _intent_bonus(question, span) - rank * 0.01 - max(0, len(span) - 300) / 5000
            doc = names.get(hit['document_id'], hit['document_id'][:12])
            found.append(dict(document=doc, page=int(hit['page']), text=span, score=score))
    result = []
    for row in sorted(found, key=lambda x: x['score'], reverse=True):
        if any((x['document'], x['page']) == (row['document'], row['page']) and
               (x['text'] in row['text'] or row['text'] in x['text']) for x in result):
            continue
        result.append(row)
        if len(result) == limit:
            break
    return result


def generate_d(model, question, hits, c_plus, names=None):
    """Reconsider a single-source C+ result, retaining it on selector failure.

    Multi-source answers and comparisons retain C+ unchanged. The caller supplies
    the frozen C+ result so the experiment does not rerun its generation.
    """
    names = document_names() if names is None else names
    accepted = (not c_plus.get('insufficient', True) and not c_plus.get('unsupported', True)
                and bool(c_plus.get('valid_citations')))
    excerpts = c_plus.get('source_excerpts') or []
    if re.match(r'^\s*compare\b', question, re.I) or (accepted and len(excerpts) != 1):
        return c_plus
    if len({h.get('procedure_id') for h in hits if h.get('procedure_id')}) > 1:
        return c_plus
    candidates = ranked_candidates(question, hits, names, limit=3)
    if accepted:
        original = excerpts[0]
        quote = _source(original.get('text', ''))
        valid = any(names.get(h['document_id'], h['document_id'][:12]) == original.get('document')
                    and int(h['page']) == original.get('page')
                    and quote and quote in _source(h.get('context') or h.get('text') or '')
                    for h in hits[:5] if h.get('document_id') and h.get('page') is not None)
        if not valid:
            return c_plus
        # Keep the original available to the selector even if its rank is low.
        candidates = [x for x in candidates if (x['document'], x['page'], x['text']) !=
                      (original.get('document'), original.get('page'), quote)][:2]
        candidates.append(dict(document=original['document'], page=original['page'], text=quote))
    if not candidates:
        return c_plus
    try:
        raw, selected = select_source_answer(model, question, candidates)
    except (RuntimeError, ValueError, OSError):
        return c_plus if accepted else _abstain('Ranked source selection failed.')
    if not selected:
        return c_plus if accepted else _abstain('No ranked source selected.', raw)
    if accepted and selected['text'] == _source(excerpts[0].get('text', '')):
        return c_plus
    selected = expand_selected_passage(question, selected, hits[:5], names)
    citations = [(selected['document'], selected['page'])]
    excerpt = {k: selected[k] for k in ('document', 'page', 'text')}
    return {'answer': selected['text'], 'citations': citations, 'valid_citations': citations,
            'invalid_citations': [], 'uncertainty': 'Verbatim ranked source window. Review the cited page.',
            'insufficient': False, 'unsupported': False, 'source_excerpts': [excerpt],
            'candidate_passages': [], 'answer_mode': 'experimental_ranked_selection', 'raw': raw}
