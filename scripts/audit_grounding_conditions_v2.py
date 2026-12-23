"""Read-only source audit alongside frozen F; no candidate is replaced."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.grounding_diagnostics_v2 import inspect_conditions


def rows(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def audit(data, predictions, synthetic):
    source = {}
    for i, row in enumerate(rows(data)):
        ident = f'synthetic-{i:03}' if synthetic else row['metadata']['id']
        if ident in source:
            raise ValueError('Duplicate source ID')
        source[ident] = next(m['content'] for m in row['messages'] if m['role'] == 'user').removeprefix('Excerpt:\n')
    preds = rows(predictions)
    if len(preds) != len(source) or {p['id'] for p in preds} != set(source):
        raise ValueError('Prediction/source mismatch')
    states, atoms, fields, spans, reasons = Counter(), Counter(), Counter(), Counter(), Counter()
    cases = []
    for pred in preds:
        text = source[pred['id']]
        for span in pred.get('verified_spans', []):
            spans['literal' if isinstance(span, str) and span in text else 'not_literal'] += 1
        result = inspect_conditions(pred['raw_output'], text)
        states[result['status']] += 1
        for atom in result['conditions']:
            atoms[atom['lexical_status']] += 1
            reasons[atom['reason']] += 1
            fields[(atom['field'], atom['lexical_status'])] += 1
        cases.append({'id': pred['id'], **result})
    return {'source_sha256': hashlib.sha256(data.read_bytes()).hexdigest(),
            'prediction_sha256': hashlib.sha256(predictions.read_bytes()).hexdigest(),
            'candidate_states': dict(states), 'condition_states': dict(atoms),
            'condition_reasons': dict(reasons),
            'fields': {f'{k[0]}:{k[1]}': v for k, v in fields.items()},
            'identified_spans': dict(spans), 'cases': cases}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('data', 'predictions', 'out'):
        p.add_argument('--' + name, required=True, type=Path)
    p.add_argument('--synthetic', action='store_true')
    args = p.parse_args()
    result = audit(args.data, args.predictions, args.synthetic)
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
