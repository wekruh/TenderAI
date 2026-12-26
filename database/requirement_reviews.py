"""Bind explicit human review events to exact requirement source locations."""
import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path

from core.decision_engine.validated import CEFR_LEVELS

ROOT = Path(__file__).resolve().parents[1]


def normalized(text):
    return ' '.join(str(text or '').split()).casefold()


def text_digest(text):
    return hashlib.sha256(normalized(text).encode()).hexdigest()


def source_contains(page, excerpt):
    """Match PDF line wrapping and typographic punctuation without dropping words."""
    def tokens(text):
        text = unicodedata.normalize('NFKC', str(text or ''))
        text = re.sub(r'-[ \t]*\r?\n[ \t]*', '', text)
        text = text.translate(str.maketrans({'’': "'", '‘': "'", '“': '"', '”': '"',
                                             '‐': '-', '‑': '-', '–': '-', '—': '-'}))
        return re.findall(r'\w+|[^\w\s]', text.casefold())

    page_tokens, excerpt_tokens = tokens(page), tokens(excerpt)
    size = len(excerpt_tokens)
    return bool(size) and any(page_tokens[i:i + size] == excerpt_tokens
                              for i in range(len(page_tokens) - size + 1))


def valid_expression(expression):
    if not isinstance(expression, dict):
        return False
    op = expression.get('op')
    if op in ('and', 'or'):
        args = expression.get('args')
        return isinstance(args, list) and bool(args) and all(valid_expression(arg) for arg in args)
    if op == 'cefr_ge':
        return (isinstance(expression.get('field'), str) and bool(expression['field'].strip())
                and expression.get('value') in CEFR_LEVELS and bool(expression.get('language')))
    if op not in ('eq', 'contains', 'ge', 'gt', 'le', 'lt'):
        return False
    field, value = expression.get('field'), expression.get('value')
    if not isinstance(field, str) or not field.strip() or value is None:
        return False
    if op in ('ge', 'gt', 'le', 'lt'):
        return type(value) in (int, float) and math.isfinite(value)
    return isinstance(value, (str, int, float, bool)) and not (
        isinstance(value, float) and not math.isfinite(value))


def linked_requirements(conn, candidate):
    """Find source-backed rows whose complete excerpt occurs in this candidate."""
    path = ROOT / candidate['document']
    if not path.is_file():
        return []
    document_id = hashlib.sha256(path.read_bytes()).hexdigest()
    page = conn.execute('select text from pages where document_id=? and page=?',
                        (document_id, candidate['page'])).fetchone()
    candidate_text = normalized(candidate['original_text'])
    if not page or not candidate_text or not source_contains(page['text'], candidate['original_text']):
        return []
    rows = conn.execute(
        '''select r.*, d.version, d.procedure_id as document_procedure_id,
                  d.lot_id as document_lot_id
           from requirements r join documents d on d.id=r.document_id
           where r.document_id=? and r.page=?''', (document_id, candidate['page'])).fetchall()
    matches = {}
    for row in rows:
        item = dict(row)
        text = normalized(item['original_text'])
        if (not text or text not in candidate_text or not item['procedure_id']
                or item['procedure_id'] != item['document_procedure_id']
                or item['lot_id'] != item['document_lot_id']):
            continue
        key = (item['procedure_id'], item['lot_id'], item['version'], text_digest(text))
        if key in matches:
            matches[key]['source_row_ids'].append(item['id'])
        else:
            item['source_row_ids'] = [item['id']]
            matches[key] = item
    return list(matches.values())


def record_linked_review(conn, candidate_id, requirement_id, reviewer, status, expression, notes):
    """Save the review and source binding in one transaction."""
    candidate = conn.execute('select * from review_candidates where id=?', (candidate_id,)).fetchone()
    if not candidate:
        raise ValueError('Review candidate not found')
    matches = linked_requirements(conn, candidate)
    selected = next((r for r in matches if r['id'] == requirement_id), None)
    if not selected:
        # Duplicate rows represent the same source excerpt.
        row = conn.execute('select * from requirements where id=?', (requirement_id,)).fetchone()
        selected = next((r for r in matches if row and
                         all(r[k] == row[k] for k in ('document_id', 'procedure_id', 'page', 'lot_id'))
                         and normalized(r['original_text']) == normalized(row['original_text'])), None)
    if not selected:
        raise ValueError('Requirement source does not match this candidate')
    return _save_review(conn, candidate_id, selected, reviewer, status, expression, notes)


def record_requirement_review(conn, requirement_id, reviewer, status, expression, notes):
    """Review an existing requirement directly against its stored source page."""
    row = conn.execute(
        '''select r.*, d.version, d.procedure_id as document_procedure_id,
                  d.lot_id as document_lot_id, p.text as page_text
           from requirements r join documents d on d.id=r.document_id
           join pages p on p.document_id=r.document_id and p.page=r.page where r.id=?''',
        (requirement_id,)).fetchone()
    if not row:
        raise ValueError('Source page not found')
    selected = dict(row)
    if (not selected['procedure_id'] or selected['procedure_id'] != selected['document_procedure_id']
            or selected['lot_id'] != selected['document_lot_id']
            or not normalized(selected['original_text'])
            or not source_contains(selected['page_text'], selected['original_text'])):
        raise ValueError('Requirement does not match its source page and scope')
    identity = [selected['document_id'], selected['procedure_id'], selected['page'],
                selected['lot_id'], selected['version'], text_digest(selected['original_text'])]
    candidate_id = 'requirement:' + hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    with conn:
        conn.execute('''insert or ignore into review_candidates(id,document,page,original_text)
                        values (?,?,?,?)''',
                     (candidate_id, selected['document_id'], selected['page'], selected['original_text']))
        return _save_review(conn, candidate_id, selected, reviewer, status, expression, notes)


def _save_review(conn, candidate_id, selected, reviewer, status, expression, notes):
    if not reviewer.strip() or status not in ('approved', 'rejected', 'uncertain', 'summary_reviewed'):
        raise ValueError('Reviewer and valid decision required')
    if status == 'summary_reviewed' and (not notes or not notes.strip() or expression is not None):
        raise ValueError('A summary review requires the exact reviewed summary and no expression')
    if not selected.get('target') or not selected.get('mandatory_status'):
        raise ValueError('Requirement target and obligation are required')
    if status == 'approved' and not valid_expression(expression):
        raise ValueError('A valid structured expression is required for approval')
    payload = json.dumps({
        'procedure_id': selected['procedure_id'], 'target': selected['target'],
        'mandatory_status': selected['mandatory_status'], 'expression': expression,
        'document_id': selected['document_id'], 'page': selected['page'],
        'lot_id': selected['lot_id'], 'version': selected['version'],
    }, ensure_ascii=False)
    with conn:
        event = conn.execute(
            'insert into review_events(candidate_id,reviewer,status,structured_json,notes) values(?,?,?,?,?)',
            (candidate_id, reviewer.strip(), status, payload, notes)).lastrowid
        conn.execute('''insert into requirement_review_links
                        (event_id,document_id,procedure_id,page,lot_id,version,text_sha256,expression_json)
                        values(?,?,?,?,?,?,?,?)''',
                     (event, selected['document_id'], selected['procedure_id'], selected['page'],
                      selected['lot_id'], selected['version'], text_digest(selected['original_text']),
                      json.dumps(expression, ensure_ascii=False) if status == 'approved' else None))
        conn.execute('''update review_candidates set status=?,reviewer=?,structured_json=?,notes=?,
                        updated_at=CURRENT_TIMESTAMP where id=?''',
                     (status, reviewer.strip(), payload, notes, candidate_id))
    return event


def apply_linked_reviews(conn, requirements):
    """Overlay the latest explicit decision while retaining the original source rows."""
    rows = conn.execute('''select l.*, e.status, e.reviewer, e.notes from requirement_review_links l
                           join review_events e on e.id=l.event_id order by l.event_id desc''').fetchall()
    latest = {}
    for row in rows:
        key = tuple(row[k] for k in ('document_id', 'procedure_id', 'page', 'lot_id', 'version', 'text_sha256'))
        latest.setdefault(key, row)
    result = []
    for raw in requirements:
        item = dict(raw)
        key = (item.get('document_id'), item.get('procedure_id'), item.get('page'),
               item.get('lot_id'), item.get('version'), text_digest(item.get('original_text')))
        review = latest.get(key)
        if review and review['reviewer'] and review['status'] == 'approved':
            try:
                expression = json.loads(review['expression_json'] or '')
            except (TypeError, ValueError):
                expression = None
            if valid_expression(expression):
                item['original_expression'] = item.get('expression')
                item['expression'] = expression
                item['verification_status'] = 'human_verified'
                item['human_review'] = {'reviewer': review['reviewer'], 'event_id': review['event_id'],
                                        'notes': review['notes']}
        elif review and review['status'] in ('rejected', 'uncertain'):
            item['verification_status'] = 'rejected' if review['status'] == 'rejected' else 'draft'
        elif review and review['reviewer'] and review['status'] == 'summary_reviewed':
            item['verification_status'] = 'summary_reviewed'
            item['summary_review'] = {'event_id': review['event_id'], 'reviewer': review['reviewer'],
                                      'notes': review['notes']}
        result.append(item)
    return result
