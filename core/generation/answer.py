"""Grounded answer generation from retrieved pages (RAG-006/RAG-007), any platform.

Evidence is labelled with readable document names (file stems) and pages so the
model can cite them; citations in the answer are then checked against what was
actually retrieved. Two prompt configurations live in prompts/: baseline.txt and
advanced.txt (JSON with answer, citations, uncertainty).
"""
import json
import pathlib
import re

from finetune.schema import parse_output

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROMPTS = ('baseline', 'advanced')
INSUFFICIENT = ('insufficient', 'not enough evidence', 'no relevant evidence', 'does not contain', 'not provided',
                'not stated', 'cannot be determined', 'no information', 'yetersiz', 'bulunmuyor')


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


def _structured_citations(cites):
    out = []
    for c in cites:
        if isinstance(c, dict):
            page = c.get('page') or c.get('sayfa')
            doc = c.get('document') or c.get('document_id') or c.get('doc') or c.get('source') or c.get('id')
            if doc:  # models also write ids such as "EuroHPC_admin_page_17" or "EuroHPC_admin, page 17"
                doc = re.sub(r'[\s_,-]*(page|sayfa|p\.?)[\s_]*\d+\s*$', '', str(doc), flags=re.IGNORECASE).strip() or None
            try:
                out.append((doc, int(str(page).strip())))
            except (TypeError, ValueError):
                out.extend(cited_pages(json.dumps(c, ensure_ascii=False)))
        else:
            out.extend(cited_pages(str(c)))
    return out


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
    retrieved = {(names.get(h['document_id'], h['document_id'][:12]).lower(), int(h['page'])) for h in hits}
    ok, bad = [], []
    for doc, page in citations:
        # A citation must name the document: a bare page number cannot be checked against the right tender.
        match = bool(doc) and (doc.lower(), page) in retrieved
        (ok if match else bad).append((doc, page))
    return ok, bad


def generate_answer(model, question, hits, prompt='advanced', max_new_tokens=300):
    """Run a LocalModel (adapter off) on the retrieved evidence and check the citations."""
    names = document_names()
    raw = model.chat(build_messages(question, hits, prompt, names), adapter=False, max_new_tokens=max_new_tokens)
    parsed = parse_answer(raw, prompt)
    parsed['valid_citations'], parsed['invalid_citations'] = check_citations(parsed['citations'], hits, names)
    parsed['raw'] = raw
    return parsed
