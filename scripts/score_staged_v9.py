"""Score frozen V9 predictions against separately held references."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.metrics import aggregate, score_one
from finetune.schema import parse_output
from finetune.schema_v2 import from_v1, to_v1


def canonical(obj):
    def norm(x):
        if isinstance(x, dict):
            out = {k: norm(v) for k, v in x.items()}
            if out.get('op') in ('and', 'or') and isinstance(out.get('args'), list):
                out['args'].sort(key=lambda v: json.dumps(v, sort_keys=True))
            return out
        if isinstance(x, list):
            return [norm(v) for v in x]
        return x
    return json.dumps(norm(obj), sort_keys=True, ensure_ascii=False)


def score_v2(predictions, gold):
    preds, refs = rows(predictions), rows(gold)
    lookup = {r['id']: r['target'] for r in refs}
    if len(lookup) != len(refs) or len(preds) != len(lookup) or {p['id'] for p in preds} != set(lookup):
        raise ValueError('Reference IDs differ')
    exact, compatible, legacy, actions = 0, 0, [], Counter()
    for p in preds:
        ref, result = lookup[p['id']], p['result']
        exact += canonical(result['v2']) == canonical(ref)
        actions[result['action']] += 1
        try:
            legacy_ref = to_v1(ref)
        except ValueError:
            continue
        compatible += 1
        legacy.append(score_one(result['v1'], legacy_ref))
    return {'n': len(preds), 'v2_exact': exact, 'v1_compatible_n': compatible,
            'v1_compatible_scores': aggregate(legacy), 'actions': dict(actions)}


def rows(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def score(predictions, gold):
    preds, refs = rows(predictions), rows(gold)
    lookup = {r['id']: r['target'] for r in refs}
    if len(lookup) != len(refs) or len(preds) != len(lookup) or {p['id'] for p in preds} != set(lookup):
        raise ValueError('Reference IDs differ')
    before, after, cases, actions = [], [], [], Counter()
    for p in preds:
        ref = lookup[p['id']]
        x = score_one(p['baseline_raw'], ref)
        y = score_one(p['result']['v1'], ref)
        before.append(x)
        after.append(y)
        actions[p['result']['action']] += 1
        cases.append({'id': p['id'], 'action': p['result']['action'], 'baseline': x, 'staged': y})
    return {'baseline': aggregate(before), 'staged': aggregate(after), 'actions': dict(actions),
            'exact_gains': sum(not a['exact'] and b['exact'] for a, b in zip(before, after)),
            'exact_losses': sum(a['exact'] and not b['exact'] for a, b in zip(before, after)), 'cases': cases}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('predictions', 'gold', 'out'):
        p.add_argument('--' + key, type=Path, required=True)
    p.add_argument('--v2', action='store_true')
    args = p.parse_args()
    result = score_v2(args.predictions, args.gold) if args.v2 else score(args.predictions, args.gold)
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
