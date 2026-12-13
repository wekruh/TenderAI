"""Real (non-synthetic) held-out test examples for the base vs fine-tuned comparison.

Labels follow finetune/schema.py. Every example records its source document,
page and review state. Labels drafted by an AI assistant stay ``draft`` until a
named team member verifies them; report results on drafts as preliminary.

Add new real excerpts to REAL below (or to data/finetune/test_real_extra.jsonl
in the same format) and run:  python finetune/real_test.py
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.schema import messages, validate_target

DRAFT = {'status': 'draft', 'drafted_by': 'Claude (AI assistant), 2026-12-08', 'reviewer': None}
REAL = [
    {'id': 'euspa_t5', 'review': {'status': 'human_verified', 'drafted_by': 'Claude (AI assistant), 2026-12-08', 'reviewer': 'Mohammed Mustafa Kareem Kareem', 'notes': '', 'reviewed_at': '2026-12-13'}, 'procedure': 'EUSPA/OP/04/25', 'document': 'EUSPA_OP_04_25', 'page': 40,
     'text': 'The Tenderer must have ISO 27001 certification or equivalent or be ISO 27001 compliant',
     'target': {'type': 'certification', 'scope': 'company', 'mandatory': 'mandatory', 'expression': {'op': 'or', 'args': [
         {'op': 'contains', 'field': 'certifications', 'value': 'ISO 27001', 'equivalent_accepted': True},
         {'op': 'contains', 'field': 'certifications', 'value': 'ISO 27001 compliant'}]}}},
    {'id': 'euspa_t6', 'review': {'status': 'human_verified', 'drafted_by': 'Claude (AI assistant), 2026-12-08', 'reviewer': 'Mohammed Mustafa Kareem Kareem', 'notes': '', 'reviewed_at': '2026-12-13'}, 'procedure': 'EUSPA/OP/04/25', 'document': 'EUSPA_OP_04_25', 'page': 41,
     'text': 'The Tenderer must provide a reference to exactly 2 software development projects in the leading role, successfully executed and implemented in production in past 3 years.',
     'target': {'type': 'past_projects', 'scope': 'company', 'mandatory': 'mandatory', 'expression':
                {'op': 'ge', 'field': 'similar_projects', 'value': 2, 'window_years': 3, 'domain': 'software_development', 'leading_role': True}},
     'note': '"exactly 2" is the number of references to submit; the capability condition is having at least 2.'},
    {'id': 'hpc_t1', 'review': {'status': 'human_verified', 'drafted_by': 'Claude (AI assistant), 2026-12-08', 'reviewer': 'Mohammed Mustafa Kareem Kareem', 'notes': '', 'reviewed_at': '2026-12-13'}, 'procedure': 'EUROHPC/2026/OP/0004', 'document': 'EuroHPC_admin', 'page': 18,
     'text': 'At least 1 similar (in scope and complexity) project operational in the last three years preceding the tender submission deadline.',
     'target': {'type': 'past_projects', 'scope': 'company', 'mandatory': 'mandatory', 'expression':
                {'op': 'ge', 'field': 'similar_projects', 'value': 1, 'window_years': 3}}},
    {'id': 'eurofound_b2', 'review': {'status': 'human_verified', 'drafted_by': 'Claude (AI assistant), 2026-12-08', 'reviewer': 'Mohammed Mustafa Kareem Kareem', 'notes': '', 'reviewed_at': '2026-12-13'}, 'procedure': '210901/8077', 'document': 'Eurofound_210901_8077', 'page': 31,
     'text': 'At least 3 years of professional experience in developing data pipelines;',
     'target': {'type': 'staff_experience', 'scope': 'staff', 'mandatory': 'mandatory', 'expression':
                {'op': 'ge', 'field': 'experience_years', 'value': 3, 'domain': 'data_analytics'}},
     'note': 'The page lists this under the Data Engineer profile, but the excerpt itself names no role, so no role is labelled '
             '(task rule: only what the excerpt states). Corrected 2026-12-09 after the first run; the correction applies to every model.'},
]


def load_extra(path=ROOT / 'data/finetune/test_real_extra.jsonl'):
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()]


def build():
    rows = []
    for ex in REAL + load_extra():
        errs = validate_target(ex['target'])
        if errs:
            raise ValueError(f'{ex["id"]}: {errs}')
        meta = {k: ex.get(k) for k in ('id', 'procedure', 'document', 'page', 'note')}
        meta.update(origin='real_document', review=ex.get('review', DRAFT))
        rows.append({'messages': messages(ex['text'], ex['target']), 'metadata': meta})
    return rows


if __name__ == '__main__':
    rows = build()
    out = ROOT / 'data/finetune/test_real.jsonl'
    out.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
    verified = sum(r['metadata']['review'].get('status') == 'human_verified' for r in rows)
    print('test_real', len(rows), 'human_verified', verified)
