"""Re-score paired frozen F outputs without loading a model."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.metrics import aggregate, score_one


def load(path):
    settings = json.loads((path / 'settings.json').read_text(encoding='utf-8'))
    if settings.get('method') != 'F':
        raise ValueError('Expected F protocol')
    rows = [json.loads(line) for line in (path / 'predictions.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    indexed = {row['id']: row for row in rows}
    if not rows or len(indexed) != len(rows):
        raise ValueError('Empty or duplicate predictions')
    return settings, indexed


def compare(baseline, candidate):
    a, before = load(baseline)
    b, after = load(candidate)
    for key in ('method', 'model', 'revision', 'data_sha256', 'synthetic', 'decoding',
                'max_new_tokens', 'identify_max_new_tokens', 'grounding_prompt', 'identify_prompt', 'seed'):
        if a.get(key, False if key == 'synthetic' else None) != b.get(key, False if key == 'synthetic' else None):
            raise ValueError(f'Protocol mismatch: {key}')
    if before.keys() != after.keys():
        raise ValueError('Case IDs differ')
    scores_a, scores_b, cases, exact = [], [], [], Counter()
    for ident, old in before.items():
        new = after[ident]
        for key in ('reference', 'document', 'procedure', 'page'):
            if old.get(key) != new.get(key):
                raise ValueError(f'Reference mismatch: {ident} {key}')
        x, y = score_one(old['raw_output'], old['reference']), score_one(new['raw_output'], old['reference'])
        scores_a.append(x)
        scores_b.append(y)
        exact[(x['exact'], y['exact'])] += 1
        cases.append({'id': ident, 'baseline': x, 'candidate': y,
                      'baseline_seconds': old['seconds'], 'candidate_seconds': new['seconds']})
    x, y = aggregate(scores_a), aggregate(scores_b)
    return {'baseline': x, 'candidate': y, 'delta': {k: round(y[k] - x[k], 4) for k in x if k != 'n'},
            'exact_transitions': {str(k): v for k, v in exact.items()},
            'mean_seconds': {'baseline': sum(r['seconds'] for r in before.values()) / len(before),
                             'candidate': sum(r['seconds'] for r in after.values()) / len(after)},
            'cases': cases}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'candidate', 'out'):
        p.add_argument('--' + name, type=Path, required=True)
    args = p.parse_args()
    result = compare(args.baseline, args.candidate)
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(json.dumps({k: v for k, v in result.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
