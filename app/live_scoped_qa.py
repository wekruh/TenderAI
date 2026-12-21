"""CPU-only source-bound QA over the application's ingested page records."""
import os
import re

from app.stage22_scope import ScopeIndex
from app.stage22_verify import verify
from app.stage17_answer import _fail
from app.stage16_evidence import select
from app.stage17_answer import hybrid
from app.stage14_guard import refine
from app.stage19_answer import answer as indexed_answer
from app.stage19_index import page_records
from scripts.stage19_incremental import incremental, norm


def _baseline(question, pages, scope):
    """Run the live CPU paths with the same scoped document evidence."""
    evidence = [dict(scope, page=page, text=text) for page, text in pages.items()]
    prepared = dict(hits=[])
    selected = select(question, evidence, prepared)
    prior = refine(question, selected or _fail('no_typed_field'), evidence)
    stage17 = hybrid(question, evidence, prepared, prior, mode='rules')
    records = (record for page, text in pages.items()
               for record in page_records(text, page, scope)
               if record['kind'] in ('page', 'field', 'heading'))
    candidate = indexed_answer(question, None, scope, records=records)
    return incremental(stage17, candidate, scope, {p: norm(t) for p, t in pages.items()})['output']


def _bind_baseline(result, pages, scope, index):
    """Attach exact offsets; reject any inherited evidence outside this document."""
    if not isinstance(result, dict) or result.get('status') != 'answered':
        return _fail('no_live_baseline')
    sources = []
    for source in result.get('sources') or []:
        if not isinstance(source, dict) or any(source.get(k) != scope[k] for k in
                ('document_id', 'procedure_id', 'lot_id', 'version')):
            return _fail('baseline_scope_conflict')
        page, quote = source.get('page'), source.get('quote')
        text = pages.get(page, '')
        start = text.find(quote) if isinstance(quote, str) and quote else -1
        if start < 0:
            return _fail('baseline_quote_mismatch')
        bound = dict(scope, page=page, quote=quote, start=start, end=start + len(quote))
        if not index.bind_source(bound, scope):
            return _fail('baseline_quote_mismatch')
        sources.append(bound)
    if not sources:
        return _fail('baseline_missing_source')
    return dict(result, sources=sources)


def live_answer(conn, question, hits):
    """Return None for the existing generator's unsupported-intent path."""
    ids = list(dict.fromkeys(h.get('document_id') for h in hits if h.get('document_id')))
    named_lot = bool(re.search(r'\blot\b', question, re.I))
    results = []
    for doc_id in ids:
        if not re.fullmatch(r'[0-9a-f]{64}', str(doc_id)):
            continue
        doc = conn.execute(
            'select id,procedure_id,lot_id,version from documents where id=?', (doc_id,)
        ).fetchone()
        if not doc or not doc['procedure_id']:
            continue
        scope = dict(document_id=doc['id'], procedure_id=doc['procedure_id'],
                     lot_id=doc['lot_id'], version=doc['version'] or 'unspecified',
                     sha256=doc['id'])
        rows = conn.execute('select page,text from pages where document_id=? order by page',
                            (doc_id,)).fetchall()
        pages = {p['page']: p['text'] for p in rows}
        index = ScopeIndex(dict(scope, kind='page', page=p['page'], text=p['text'])
                           for p in rows)
        query = index.query(question, scope, cross_page=True)
        baseline = _bind_baseline(_baseline(question, pages, scope), pages, scope, index)
        # A named lot must have a scoped candidate; never inherit an overall value.
        if named_lot:
            baseline = _fail('lot_requires_scoped_candidate')
        result = verify(question, baseline, query['candidates'],
                        scope, index, mode='targeted')
        if result.get('guard_reason') == 'conflicting_candidates':
            return result
        if result.get('status') == 'answered':
            results.append(result)
    if len(results) != 1:
        if not results and not named_lot:
            return (_fail('no_scoped_answer') if os.environ.get('TENDERAI_SCOPED_ONLY') == '1'
                    else None)
        return _fail('ambiguous_document' if results else 'no_scoped_field')
    return results[0]


def display_result(result, hits):
    """Adapt exact indexed evidence to the existing answer panel contract."""
    citations, excerpts = [], []
    for source in result.get('sources', []):
        doc_id = source['document_id']
        hit = next((h for h in hits if h.get('document_id') == doc_id), {})
        name = hit.get('document_name') or doc_id[:12]
        citations.append((name, source['page']))
        excerpts.append(dict(document=name, page=source['page'], text=source['quote']))
    scope = result.get('sources', [{}])[0] if result.get('sources') else {}
    uncertainty = result.get('uncertainty', '')
    if scope:
        uncertainty += (f" Procedure: {scope['procedure_id']}; lot: {scope.get('section_lot') or 'overall'};"
                        f" version: {scope['version']}.")
    return dict(answer=result.get('answer', ''), insufficient=result.get('insufficient', True),
                unsupported=False, uncertainty=uncertainty,
                valid_citations=citations, invalid_citations=[], citations=citations,
                source_excerpts=excerpts, raw='', json_valid=True,
                answer_mode='scoped_extraction')
