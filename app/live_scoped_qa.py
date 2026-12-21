"""CPU-only source-bound QA over the application's ingested page records."""
import re

from app.stage22_scope import ScopeIndex, _intent
from app.stage22_verify import verify
from app.stage17_answer import _fail


def live_answer(conn, question, hits):
    """Return None for the existing generator's unsupported-intent path."""
    ids = list(dict.fromkeys(h.get('document_id') for h in hits if h.get('document_id')))
    named_lot = bool(re.search(r'\blot\b', question, re.I))
    field, _, _ = _intent(question)
    if not field and not named_lot:
        return None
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
        pages = conn.execute('select page,text from pages where document_id=? order by page',
                             (doc_id,)).fetchall()
        index = ScopeIndex(dict(scope, kind='page', page=p['page'], text=p['text'])
                           for p in pages)
        query = index.query(question, scope, cross_page=True)
        # No fabricated baseline: live requests have no cached Stage 19 prediction.
        result = verify(question, _fail('no_live_baseline'), query['candidates'],
                        scope, index, mode='targeted')
        if result.get('guard_reason') == 'conflicting_candidates':
            return result
        if result.get('status') == 'answered':
            results.append(result)
    if len(results) != 1:
        if not results and not named_lot:
            return None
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
