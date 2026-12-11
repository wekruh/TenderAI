"""Evaluation case loading and validation (EVAL-001).

A case is one JSON object per line in ``data/eval/eval_cases.jsonl``. Cases are
drafted by people or AI assistants and only count as ground truth once a named
human reviewer has checked them (``review.status == 'human_verified'``).

Two kinds of expected answers are supported:

* document evidence: ``evidence`` lists ``{document, page, quote}``; the quote
  must occur on that PDF page (checked when the PDF is available locally);
* structured/API facts: ``check`` describes a deterministic query over the TED
  notice snapshot, so the expected value can be recomputed instead of trusted.
"""
import json
import pathlib
import re
import unicodedata
from collections import Counter
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[2]
CASES = ROOT / 'data/eval/eval_cases.jsonl'
SOURCES = ROOT / 'docs/SOURCE_DOCUMENTS.json'
TED_SNAPSHOT = ROOT / 'data/samples/ted_notices.json'
REVIEWERS = ROOT / 'data/eval/reviewers.json'
AI_REVIEWER_TERMS = ('claude', 'codex', 'gpt', 'chatgpt', 'gemini', 'copilot', 'cursor', 'anthropic', 'openai')

CATEGORIES = {
    'factual',            # single fact on one page
    'numeric',            # number/threshold/amount/date on one page
    'multi_hop',          # needs two or more passages of the same document
    'cross_document',     # compares or combines two or more tender documents
    'multi_source',       # combines documents with database/API data
    'structured',         # answerable from the structured notices database/API
    'alternatives',       # requirement with OR/equivalent options
    'insufficient',       # corpus does not contain the answer; must say so
    'scope',              # must not mix procedures/lots (cross-tender leakage)
}
DIFFICULTIES = {'easy', 'medium', 'hard'}
SOURCE_KINDS = {'document', 'database', 'api'}
REVIEW_STATES = {'draft', 'human_verified', 'rejected'}
REQUIRED = ('id', 'question', 'category', 'difficulty', 'sources', 'expected_answer', 'review')


def normalize(text):
    """Make PDF text and quotes comparable (ligatures, hyphenation, whitespace)."""
    text = unicodedata.normalize('NFKC', text or '')
    text = text.replace('­', '').replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')
    text = re.sub(r'-\s*\n\s*', '', text)
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r' ([,.;:)])', r'\1', text)  # table cells often leave a space before punctuation ("role ,")
    return text.strip().lower()


def load(path=CASES):
    cases = []
    with open(path, encoding='utf-8') as f:
        for number, line in enumerate(f, 1):
            if line.strip():
                try:
                    cases.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise ValueError(f'line {number}: invalid JSON ({e})') from e
    return cases


def source_documents():
    """Map document key (file stem) -> source entry with path, url and sha256."""
    return {pathlib.Path(e['path']).stem: e for e in json.loads(SOURCES.read_text())}


def _ted_rows(snapshot):
    for n in snapshot:
        yield {
            'publication_number': n['publication-number'],
            'form_type': n.get('form-type'),
            'notice_type': n.get('notice-type'),
            'month': (n.get('publication-date') or '')[:7],
            'year': (n.get('publication-date') or '')[:4],
            'cpv': set(n.get('classification-cpv') or []),
            'procedure_id': n.get('procedure-identifier'),
            'buyer': next(iter((n.get('buyer-name') or {}).values()), [None])[0],
            'country': (n.get('notice-title') or {}).get('eng', '').split(' – ')[0],
        }


def _matches(row, where):
    for key, value in where.items():
        if key == 'cpv':
            if value not in row['cpv']:
                return False
        elif key == 'has_procedure_id':
            if bool(row['procedure_id']) != value:
                return False
        elif row.get(key) != value:
            return False
    return True


def run_check(check, snapshot):
    """Recompute a structured expected answer from the TED snapshot or decision engine."""
    kind = check['kind']
    if kind == 'rule':
        # Company facts (database) checked against a document requirement with the
        # deterministic engine; the LLM must not decide eligibility itself.
        from core.decision_engine.validated import evaluate
        return evaluate(check['expression'], check['facts'], check.get('as_of'), check.get('scope'))
    rows =[r for r in _ted_rows(snapshot) if _matches(r, check.get('where', {}))]
    if kind == 'count':
        return len(rows)
    if kind == 'list':
        return sorted(r[check['field']] for r in rows)
    if kind == 'argmax':
        counts = Counter(r[check['field']] for r in rows)
        best = max(counts.values())
        return sorted(k for k, v in counts.items() if v == best)
    if kind == 'shared_procedure':
        groups = {}
        for r in rows:
            if r['procedure_id']:
                groups.setdefault(r['procedure_id'], []).append(r['publication_number'])
        return sorted(sorted(v) for v in groups.values() if len(v) > 1)
    raise ValueError(f'unknown check kind: {kind}')


def page_text(pdf_path, page, _cache={}):
    from pypdf import PdfReader
    key = str(pdf_path)
    if key not in _cache:
        _cache[key] = [p.extract_text() or '' for p in PdfReader(pdf_path).pages]
    pages = _cache[key]
    if not 1 <= page <= len(pages):
        return None
    return pages[page - 1]


def validate(cases, snapshot=None, documents=None, check_pdfs=True, reviewers=None):
    """Return (errors, warnings, report). Errors make the set unusable."""
    errors, warnings = [], []
    documents = documents if documents is not None else source_documents()
    snapshot = snapshot if snapshot is not None else json.loads(TED_SNAPSHOT.read_text())
    if reviewers is None:
        reviewers = json.loads(REVIEWERS.read_text(encoding='utf-8')).get('reviewers', [])
    allowed_reviewers = {name.strip().casefold() for name in reviewers if isinstance(name, str) and name.strip()}
    ids = Counter(c.get('id') for c in cases)
    quote_status = Counter()
    for c in cases:
        cid = c.get('id', '<missing id>')
        missing = [k for k in REQUIRED if k not in c]
        if missing:
            errors.append(f'{cid}: missing fields {missing}')
            continue
        if ids[cid] > 1:
            errors.append(f'{cid}: duplicate id')
        if c['category'] not in CATEGORIES:
            errors.append(f'{cid}: unknown category {c["category"]}')
        if c['difficulty'] not in DIFFICULTIES:
            errors.append(f'{cid}: unknown difficulty {c["difficulty"]}')
        if not c['sources'] or set(c['sources']) - SOURCE_KINDS:
            errors.append(f'{cid}: sources must be a non-empty subset of {sorted(SOURCE_KINDS)}')
        review = c['review']
        if review.get('status') not in REVIEW_STATES:
            errors.append(f'{cid}: review.status must be one of {sorted(REVIEW_STATES)}')
        if review.get('status') == 'human_verified':
            reviewer = review.get('reviewer')
            reviewer_name = reviewer.strip() if isinstance(reviewer, str) else ''
            if not reviewer_name:
                errors.append(f'{cid}: human_verified requires a named reviewer')
            elif reviewer_name.casefold() not in allowed_reviewers:
                errors.append(f'{cid}: reviewer is not in the human reviewer allowlist')
            elif re.search(r'\b(?:' + '|'.join(map(re.escape, AI_REVIEWER_TERMS)) + r')\b', reviewer_name, re.IGNORECASE):
                errors.append(f'{cid}: an AI assistant cannot be the human reviewer')
            reviewed_at = review.get('reviewed_at')
            try:
                if not isinstance(reviewed_at, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', reviewed_at.strip()):
                    raise ValueError
                date.fromisoformat(reviewed_at.strip())
            except ValueError:
                errors.append(f'{cid}: human_verified requires reviewed_at as a non-empty ISO date')
            drafted_by = review.get('drafted_by')
            if isinstance(drafted_by, str) and drafted_by.strip() and reviewer_name.casefold() == drafted_by.strip().casefold():
                errors.append(f'{cid}: reviewer must differ from drafted_by')
        evidence = c.get('evidence', [])
        if 'document' in c['sources'] and c['category'] != 'insufficient' and not evidence:
            errors.append(f'{cid}: document-based case needs evidence')
        if c['category'] == 'insufficient' and evidence:
            warnings.append(f'{cid}: insufficient-evidence case lists evidence (allowed only as near-miss context)')
        if c['category'] in ('multi_source', 'cross_document') and len(evidence) + bool(c.get('check')) < 2:
            errors.append(f'{cid}: {c["category"]} case needs at least two evidence items or evidence plus a check')
        if c['category'] == 'multi_source' and len(set(c['sources'])) < 2:
            errors.append(f'{cid}: multi_source case needs at least two source kinds')
        for ev in evidence:
            doc = documents.get(ev.get('document'))
            if not doc:
                errors.append(f'{cid}: unknown document {ev.get("document")!r}')
                continue
            if not isinstance(ev.get('page'), int) or ev['page'] < 1 or not (ev.get('quote') or '').strip():
                errors.append(f'{cid}: evidence needs positive integer page and non-empty quote')
                continue
            path = ROOT / doc['path']
            if not check_pdfs or not path.exists():
                quote_status['unchecked_pdf_missing'] += 1
                continue
            text = page_text(path, ev['page'])
            if text is None:
                errors.append(f'{cid}: {ev["document"]} has no page {ev["page"]}')
            elif normalize(ev['quote']) in normalize(text):
                quote_status['found'] += 1
            else:
                errors.append(f'{cid}: quote not found on {ev["document"]} page {ev["page"]}')
        if c.get('check'):
            if 'expected' not in c['check']:
                errors.append(f'{cid}: check.expected missing')
            else:
                try:
                    actual = run_check(c['check'], snapshot)
                except (KeyError, ValueError) as e:
                    errors.append(f'{cid}: invalid check ({e})')
                else:
                    if actual != c['check']['expected']:
                        errors.append(f'{cid}: check expected {c["check"]["expected"]!r} but snapshot gives {actual!r}')
        elif 'database' in c['sources'] or 'api' in c['sources']:
            warnings.append(f'{cid}: database/API case without a recomputable check')
    review_states = Counter(c.get('review', {}).get('status') for c in cases)
    report = {
        'cases': len(cases),
        'by_category': dict(Counter(c.get('category') for c in cases)),
        'by_difficulty': dict(Counter(c.get('difficulty') for c in cases)),
        'by_review_status': dict(review_states),
        'multi_source_cases': sum(1 for c in cases if len(set(c.get('sources', []))) > 1),
        'evidence_quotes': dict(quote_status),
    }
    if len(cases) < 20:
        warnings.append(f'only {len(cases)} cases; the brief asks for at least 20')
    if review_states.get('human_verified', 0) < 20:
        warnings.append(f'{review_states.get("human_verified", 0)} human-verified cases; at least 20 are needed before results count')
    if quote_status['unchecked_pdf_missing']:
        warnings.append(f'{quote_status["unchecked_pdf_missing"]} evidence quotes not checked because PDFs are missing (run scripts/bootstrap.py)')
    return errors, warnings, report
