"""Compare frozen F with opt-in source grounding using legacy scores."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.grounding_v2 import ground_candidate_v2, scoring_projection
from finetune.metrics import aggregate, score_one


def lines(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def evaluate(data, predictions, synthetic=False):
    rows, preds = lines(data), lines(predictions)
    sources = {}
    for i, row in enumerate(rows):
        meta = row['metadata']
        ident = f'synthetic-{i:03}' if synthetic else meta['id']
        if ident in sources:
            raise ValueError('Duplicate source ID')
        text = next(m['content'] for m in row['messages'] if m['role'] == 'user').removeprefix('Excerpt:\n')
        sources[ident] = (text, meta)
    if len(preds) != len(sources) or {p['id'] for p in preds} != set(sources):
        raise ValueError('Prediction IDs differ')
    before, after, cases, reasons = [], [], [], Counter()
    for pred in preds:
        text, meta = sources[pred['id']]
        if not synthetic and any(pred.get(k) != meta.get(k) for k in ('procedure', 'document', 'page')):
            raise ValueError('Source provenance mismatch')
        source = {'source': 'synthetic' if synthetic else meta['document'],
                  'procedure': None if synthetic else meta['procedure'],
                  'page': None if synthetic else meta['page']}
        envelope, audit = ground_candidate_v2(pred['raw_output'], text, source)
        projection = scoring_projection(envelope)
        a = score_one(pred['raw_output'], pred['reference'])
        b = score_one(projection, pred['reference'])
        before.append(a)
        after.append(b)
        reasons[audit['reason']] += 1
        cases.append({'id': pred['id'], 'audit': audit, 'v2': envelope, 'baseline': a, 'grounded': b})
    return {'baseline': aggregate(before), 'grounded': aggregate(after),
            'audit_counts': dict(reasons), 'cases': cases,
            'data_sha256': hashlib.sha256(data.read_bytes()).hexdigest(),
            'predictions_sha256': hashlib.sha256(predictions.read_bytes()).hexdigest()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('data', 'predictions', 'out'):
        p.add_argument('--' + key, required=True, type=Path)
    p.add_argument('--synthetic', action='store_true')
    args = p.parse_args()
    result = evaluate(args.data, args.predictions, args.synthetic)
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
