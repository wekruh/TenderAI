"""Recompute paired scores for frozen F and adaptive-F predictions."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.metrics import aggregate, score_one


def read(path):
    rows = [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]
    index = {r['id']: r for r in rows}
    if not rows or len(index) != len(rows):
        raise ValueError('Empty or duplicate predictions')
    return index


def compare(baseline, adaptive):
    a, b = read(baseline), read(adaptive)
    if a.keys() != b.keys():
        raise ValueError('Prediction IDs differ')
    before, after, cases, changes = [], [], [], Counter()
    for ident, old in a.items():
        new = b[ident]
        if old['reference'] != new['reference']:
            raise ValueError('Reference mismatch')
        x, y = (score_one(r['raw_output'], old['reference']) for r in (old, new))
        before.append(x)
        after.append(y)
        changes[(x['exact'], y['exact'])] += 1
        cases.append({'id': ident, 'baseline': x, 'adaptive': y})
    x, y = aggregate(before), aggregate(after)
    return {'baseline': x, 'adaptive': y, 'delta': {k: round(y[k]-x[k], 4) for k in x if k != 'n'},
            'exact_transitions': {str(k): v for k, v in changes.items()},
            'exact_gains': changes[(False, True)], 'exact_losses': changes[(True, False)],
            'mean_seconds': {'baseline': sum(r['seconds'] for r in a.values())/len(a),
                             'adaptive': sum(r['seconds'] for r in b.values())/len(b)}, 'cases': cases}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'adaptive', 'out'):
        p.add_argument('--' + name, type=Path, required=True)
    args = p.parse_args()
    result = compare(args.baseline, args.adaptive)
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
