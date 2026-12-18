"""Score frozen V2 grounding against independent synthetic oracle contrasts.

This tests verifier sensitivity using reference candidates and swapped candidates.
It does not measure model generation accuracy.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.grounding_v2 import verify_candidate
from finetune.grounding_diagnostics_v2 import inspect_conditions


def run(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != '5a3069846c7d1cffc46239d461e32feb7bd409e3ac61f2329d635f79069480c7':
        raise ValueError('Independent fixture hash mismatch')
    pairs = defaultdict(list)
    for line in path.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        pairs[row['metadata']['pair']].append(row)
    counts, cases = Counter(), []
    for pair, rows in sorted(pairs.items()):
        if len(rows) != 2:
            raise ValueError('Expected paired contrasts')
        for i, row in enumerate(rows):
            text = row['messages'][1]['content'].removeprefix('Excerpt:\n')
            for label, candidate in (('own', row), ('swapped', rows[1 - i])):
                raw = candidate['messages'][-1]['content']
                result = verify_candidate(raw, text)
                diagnostic = inspect_conditions(raw, text)
                atoms = Counter(a['lexical_status'] for a in diagnostic['conditions'])
                counts[f'{label}:{result["status"]}'] += 1
                cases.append({'id': row['metadata']['id'], 'pair': pair, 'candidate': label,
                              'status': result['status'], 'reason': result['reason'],
                              'atomic_diagnostic': dict(atoms)})
    return {'role': 'oracle_vs_swapped_candidate_sensitivity_only', 'counts': dict(counts), 'cases': cases}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    args = p.parse_args()
    result = run(args.data)
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result['counts'], indent=2))


if __name__ == '__main__':
    main()
