"""Summarize frozen V5 stage ablations without exporting source text."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.metrics import aggregate, score_one


def load(path):
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    result = {row['id']: row for row in rows}
    if len(result) != len(rows):
        raise ValueError('Duplicate case IDs')
    return result


def summarize(baseline, candidate):
    if not baseline or set(baseline) != set(candidate):
        raise ValueError('Case IDs differ')
    if any(baseline[k]['reference'] != candidate[k]['reference'] for k in baseline):
        raise ValueError('References differ')
    scores = {k: score_one(r['raw_output'], r['reference']) for k, r in candidate.items()}
    old = {k: score_one(r['raw_output'], r['reference']) for k, r in baseline.items()}
    cases = {}
    for k, s in scores.items():
        cases[k] = {
            'verified_spans': len(candidate[k]['verified_spans']),
            'missing_core': s['core_ref'] - s['core_tp'],
            'unmatched_core': s['core_pred'] - s['core_tp'],
            'schema_valid': s['schema_valid'],
            'exact': s['exact'],
            'core_tp_change': s['core_tp'] - old[k]['core_tp'],
            'core_pred_change': s['core_pred'] - old[k]['core_pred'],
        }
    return {'metrics': aggregate(list(scores.values())), 'cases': cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('baseline', 'candidate', 'out'):
        parser.add_argument('--' + key, type=Path, required=True)
    args = parser.parse_args()
    result = summarize(load(args.baseline), load(args.candidate))
    with args.out.open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)


if __name__ == '__main__':
    main()
