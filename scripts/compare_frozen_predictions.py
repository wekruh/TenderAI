"""Re-score paired frozen F predictions with the unchanged extraction metrics."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.metrics import aggregate, score_one
from scripts.run_v5_inference_experiment import strict_json


def read(path):
    rows = [json.loads(line) for line in path.read_text(encoding='utf8').splitlines() if line.strip()]
    result = {}
    for row in rows:
        if row['id'] in result:
            raise ValueError('Duplicate prediction ID')
        result[row['id']] = row
    if not result:
        raise ValueError('Empty predictions')
    return result


def compare(left, right):
    if left.keys() != right.keys():
        raise ValueError('Prediction IDs differ')
    a, b, cases = [], [], []
    for ident in sorted(left):
        x, y = left[ident], right[ident]
        if x['reference'] != y['reference']:
            raise ValueError('Reference mismatch')
        sa = score_one(x['raw_output'], x['reference'])
        sb = score_one(y['raw_output'], y['reference'])
        a.append(sa)
        b.append(sb)
        cases.append({'id': ident, 'left': sa, 'right': sb,
                      'strict_json_left': strict_json(x['raw_output']),
                      'strict_json_right': strict_json(y['raw_output'])})
    transitions = {}
    for key in ('exact', 'schema_valid', 'mandatory', 'logic_correct'):
        transitions[key] = {'gained': [c['id'] for c in cases if not c['left'][key] and c['right'][key]],
                            'lost': [c['id'] for c in cases if c['left'][key] and not c['right'][key]]}
    return {'left': aggregate(a), 'right': aggregate(b), 'transitions': transitions,
            'strict_json_left': sum(c['strict_json_left'] for c in cases),
            'strict_json_right': sum(c['strict_json_right'] for c in cases), 'cases': cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--left', type=Path, required=True)
    parser.add_argument('--right', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = compare(read(args.left), read(args.right))
    with args.out.open('x', encoding='utf8') as out:
        json.dump(result, out, indent=2)
    print(json.dumps({k: result[k] for k in ('left', 'right', 'transitions')}, indent=2))


if __name__ == '__main__':
    main()
