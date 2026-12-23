"""Read-only TenderGrowth diagnostic on five archived reviewed excerpts."""
import argparse
import hashlib
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.extraction.model_extractor import to_engine
from core.growth.compare import compare_growth

IDS = ('euspa_t6', 'hpc_t1', 'eurofound_b2', 'eacea_senior', 'ec_patch')


def normalize(text):
    text = unicodedata.normalize('NFKC', text).replace('‐', '-').replace('‑', '-')
    return ' '.join(text.split()).casefold()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    from pypdf import PdfReader
    rows = [json.loads(line) for line in (ROOT / 'data/finetune/test_real.jsonl').read_text(encoding='utf-8').splitlines()]
    manifest = json.loads((ROOT / 'docs/SOURCE_DOCUMENTS.json').read_text(encoding='utf-8'))
    sources = {Path(item['path']).stem: item for item in manifest}
    requirements, scenarios, audits = [], [], []
    for row in rows:
        meta = row['metadata']
        if meta['id'] not in IDS:
            continue
        source = sources[meta['document']]
        path = ROOT / source['path']
        if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
            raise ValueError('PDF checksum mismatch')
        excerpt = row['messages'][1]['content'].removeprefix('Excerpt:\n')
        page_text = PdfReader(path).pages[meta['page'] - 1].extract_text() or ''
        match = normalize(excerpt) in normalize(page_text)
        review = meta.get('review', {}).get('status', 'unknown')
        expression = to_engine(json.loads(row['messages'][-1]['content'])['expression'])
        if review != 'human_verified' or not expression or 'field' not in expression or not match:
            audits.append({'id': meta['id'], 'page_match': match, 'review': review, 'skipped': True})
            continue
        req = {'id': meta['id'], 'procedure_id': meta['procedure'], 'document_id': source['sha256'],
               'document_name': meta['document'], 'page': meta['page'], 'original_text': excerpt,
               'verification_status': review, 'expression': expression}
        requirements.append(req)
        value = expression['value']
        op = expression['op']
        if op == 'contains':
            value = [value]
        elif op == 'gt':
            value += 1
        elif op == 'lt':
            value -= 1
        elif op not in ('eq', 'ge', 'le'):
            raise ValueError('Unsupported diagnostic operator')
        fact = {'value': value, **{k: expression[k] for k in ('currency', 'equivalent_accepted') if k in expression}}
        scenarios.append({'name': 'Hypothetical ' + meta['id'], 'changes': {expression['field']: fact}})
        audits.append({'id': meta['id'], 'page_match': match, 'review': review, 'skipped': False})
    result = compare_growth(requirements, {}, scenarios)
    baseline = result['results']['Baseline']['opportunities']
    if any(o['counts']['satisfied'] for o in baseline):
        raise AssertionError('Missing baseline facts must remain unknown')
    with args.out.open('x', encoding='utf-8') as out:
        json.dump({'scope': 'Archived reviewed excerpts, hypothetical facts, examined criteria only',
                   'source_checks': audits, 'comparison': result}, out, indent=2, ensure_ascii=False)


if __name__ == '__main__':
    main()
