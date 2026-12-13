"""Grounded answer generation from retrieved pages (RAG-006/RAG-007), any platform.

Evidence is labelled with readable document names (file stems) and pages so the
model can cite them; citations in the answer are then checked against what was
actually retrieved. Two prompt configurations live in prompts/: baseline.txt and
advanced.txt (JSON with answer, citations, uncertainty).
"""
import json
import pathlib
import re
from decimal import Decimal, InvalidOperation

from finetune.schema import parse_output

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROMPTS = ('baseline', 'advanced')
INSUFFICIENT = ('insufficient', 'not enough evidence', 'no relevant evidence', 'does not contain', 'not provided',
                'not stated', 'not specified', 'cannot be determined', 'no information', 'yetersiz', 'bulunmuyor')


def document_names():
    """sha256 document id -> readable name (file stem) from docs/SOURCE_DOCUMENTS.json."""
    path = ROOT / 'docs/SOURCE_DOCUMENTS.json'
    if not path.exists():
        return {}
    return {e['sha256']: pathlib.Path(e['path']).stem for e in json.loads(path.read_text())}


def evidence_block(hits, names, max_chars=1500):
    lines = []
    for h in hits:
        name = names.get(h['document_id'], h['document_id'][:12])
        lines.append(f"[document {name} page {h['page']}] {h['context'][:max_chars]}")
    return '\n\n'.join(lines)


def build_messages(question, hits, prompt='advanced', names=None, max_chars=1500):
    if prompt not in PROMPTS:
        raise ValueError(f'prompt must be one of {PROMPTS}')
    system = (ROOT / f'prompts/{prompt}.txt').read_text(encoding='utf-8').strip()
    names = names if names is not None else document_names()
    user = f'Question: {question.strip()}\n\nEvidence:\n{evidence_block(hits, names, max_chars) or "(no evidence retrieved)"}'
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def cited_pages(text):
    """(document name or None, page) pairs mentioned in free text. Document names are file stems with '_'."""
    found = []
    for m in re.finditer(r'(?:([A-Za-z][A-Za-z0-9]*_[\w\-]*)[\s"\',:;(\[]*)?(?:page|p\.|s\.|sayfa)["\s:]*(\d{1,4})', text, re.I):
        found.append((m.group(1), int(m.group(2))))
    return found


# A page suffix starts after a separator: "X_page_17", "X, page 17", "X p. 17". The keyword must
# begin a token, so procedure numbers such as "EC_OP_2024_OP_0024" keep their "OP_0024".
_PAGE_SUFFIX = re.compile(r'[\s_,-]+(?:page|sayfa|p\.?)[\s_.]*\d+\s*$', re.IGNORECASE)


def _strip_page_suffix(value):
    return _PAGE_SUFFIX.sub('', value)


def _structured_citations(cites):
    out = []
    for c in cites:
        if isinstance(c, dict):
            page = c.get('page') or c.get('sayfa')
            doc = c.get('document') or c.get('document_id') or c.get('doc') or c.get('source') or c.get('id')
            if doc:  # models also write ids such as "EuroHPC_admin_page_17" or "EuroHPC_admin, page 17"
                doc = _strip_page_suffix(str(doc)).strip() or None
            try:
                out.append((doc, int(str(page).strip())))
            except (TypeError, ValueError):
                out.extend(cited_pages(json.dumps(c, ensure_ascii=False)))
        else:
            out.extend(cited_pages(str(c)))
    return out


def _canonical_document(value):
    """Canonicalize model supplied document labels for comparison with known stems."""
    value = str(value or '').strip().replace('\\\\', '/')
    value = pathlib.PurePosixPath(value).name
    value = re.sub(r'^document[_ -]+', '', value, flags=re.I)
    value = re.sub(r'\.(pdf|docx?|txt)$', '', value, flags=re.I)
    value = _strip_page_suffix(value)
    return re.sub(r'[^\w]+', '_', value, flags=re.UNICODE).strip('_').casefold()


_CURRENCY = r'(?:EUR|USD|GBP|€|\$|£)'
_NUMBER = r'\d[\d.,\s\u00a0\u202f\']*'
_STOP_CAPS = set('''the a an and or but of to in on at by for from with is are was were be been being
this that these those it its as if then than not no yes specified information and or de da ve veya ile için bir bu şu
olan olarak tarafından üzerinde altında arasında her herhangi bütün tüm daha en veya mi mı mu mü'''.split())
_GENERIC_CAPS = set('certification project tender contractor requirement criterion company lot page document'.split())


def _normal_number(raw, multiplier=''):
    value = re.sub(r"[\s\u00a0\u202f']", '', raw)
    if ',' in value and '.' in value:
        # Last separator is decimal only when it has one or two trailing digits.
        sep = ',' if value.rfind(',') > value.rfind('.') else '.'
        other = '.' if sep == ',' else ','
        value = value.replace(other, '').replace(sep, '.')
    elif ',' in value or '.' in value:
        sep = ',' if ',' in value else '.'
        pieces = value.split(sep)
        if len(pieces) > 2 or (len(pieces[-1]) == 3 and len(pieces[0]) >= 1):
            value = ''.join(pieces)
        else:
            value = '.'.join(pieces)
    try:
        number = Decimal(value)
        scale = {'million': Decimal(1_000_000), 'billion': Decimal(1_000_000_000),
                 'milyon': Decimal(1_000_000), 'milyar': Decimal(1_000_000_000)}.get(multiplier.casefold(), Decimal(1))
        return format(number * scale, 'f').rstrip('0').rstrip('.') if '.' in format(number * scale, 'f') else format(number * scale, 'f')
    except InvalidOperation:
        return value


def _key_answer_terms(answer):
    """Extract numeric and named anchors, ignoring sentence/line-initial capitals."""
    text = str(answer or '')
    terms = set()
    number_pattern = re.compile(rf'(?<![\w])(?:{_CURRENCY}\s*)?({_NUMBER})(?:\s*(million|billion|milyon|milyar))?(?:\s*{_CURRENCY})?(?:\s*%)?', re.I)
    for match in number_pattern.finditer(text):
        terms.add('num:' + _normal_number(match.group(1), match.group(2) or ''))

    # Named multiword phrases and codes are anchors. Single capitalized words are
    # ignored; sentence/line starts commonly capitalize ordinary prose.
    for match in re.finditer(r'(?<!\w)[A-Z][A-Za-z0-9]*(?:[&/-][A-Za-z0-9]+)*(?:[\s-]+[A-Z][A-Za-z0-9]*(?:[&/-][A-Za-z0-9]+)*)*', text):
        phrase = match.group(0).strip()
        words = re.findall(r'[A-Za-z]+', phrase)
        code = bool(re.search(r'\d', phrase)) or (phrase.isupper() and len(phrase) > 1 and phrase not in {'EUR', 'USD', 'GBP'})
        norm = re.sub(r'[\s-]+', ' ', phrase).casefold()
        meaningful = len(words) > 1 and any(w.casefold() not in _STOP_CAPS | _GENERIC_CAPS for w in words)
        if code or meaningful:
            terms.add('name:' + norm)
    return terms


def _answer_supported(answer, citations, hits, names):
    retrieved = {}
    for hit in hits:
        name = names.get(hit['document_id'], hit['document_id'][:12])
        retrieved[(_canonical_document(name), int(hit['page']))] = str(hit.get('context') or hit.get('text') or '')
    pages = [retrieved[(_canonical_document(doc), page)] for doc, page in citations
             if doc and (_canonical_document(doc), page) in retrieved]
    if not pages:
        return False
    terms = _key_answer_terms(answer)
    if not terms:
        return True
    evidence_terms = set().union(*(_key_answer_terms(page) for page in pages))
    return terms <= evidence_terms


def parse_answer(raw, prompt):
    """Return {'answer', 'citations': [(doc, page)], 'uncertainty', 'json_valid', 'insufficient'}."""
    data = parse_output(raw) if prompt == 'advanced' else None
    if isinstance(data, dict) and 'answer' in data:
        answer = str(data.get('answer', ''))
        cites = data.get('citations') or []
        citations = _structured_citations(cites if isinstance(cites, list) else [cites]) or cited_pages(answer)
        uncertainty = str(data.get('uncertainty', ''))
        json_valid = True
    else:
        answer, citations, uncertainty, json_valid = raw.strip(), cited_pages(raw), '', False
    low = (answer + ' ' + uncertainty).lower()
    return {'answer': answer, 'citations': citations, 'uncertainty': uncertainty, 'json_valid': json_valid,
            'insufficient': any(k in low for k in INSUFFICIENT)}


def check_citations(citations, hits, names):
    """Split citations into those that point at a retrieved page and those that do not."""
    retrieved = {(_canonical_document(names.get(h['document_id'], h['document_id'][:12])), int(h['page'])) for h in hits}
    ok, bad = [], []
    for doc, page in citations:
        # A citation must name the document: a bare page number cannot be checked against the right tender.
        match = bool(doc) and (_canonical_document(doc), page) in retrieved
        (ok if match else bad).append((doc, page))
    return ok, bad


def generate_answer(model, question, hits, prompt='advanced', max_new_tokens=300):
    """Run a LocalModel (adapter off) on the retrieved evidence and check the citations."""
    names = document_names()
    raw = model.chat(build_messages(question, hits, prompt, names), adapter=False, max_new_tokens=max_new_tokens)
    parsed = parse_answer(raw, prompt)
    parsed['valid_citations'], parsed['invalid_citations'] = check_citations(parsed['citations'], hits, names)
    parsed['unsupported'] = not parsed['valid_citations'] or not _answer_supported(
        parsed['answer'], parsed['valid_citations'], hits, names)
    parsed['raw'] = raw
    return parsed
