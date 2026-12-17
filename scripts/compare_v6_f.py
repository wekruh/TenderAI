"""Compare V6-A F with saved V5 F on identical real and synthetic cases."""
import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.metrics import aggregate, score_one
from scripts.run_v5_inference_experiment import strict_json


def read(path):
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    result = {r['id']: r for r in rows}
    if len(result) != len(rows):
        raise ValueError('Duplicate IDs')
    return result


def compare(baseline_path, candidate_path):
    baseline, candidate = read(baseline_path), read(candidate_path)
    if not baseline or set(baseline) != set(candidate):
        raise ValueError('Case IDs differ')
    if any(baseline[k]['reference'] != candidate[k]['reference'] for k in baseline):
        raise ValueError('Reference mismatch')
    def summary(rows):
        scores = [score_one(r['raw_output'], r['reference']) for r in rows.values()]
        return {'metrics': aggregate(scores), 'strict_json': sum(strict_json(r['raw_output']) for r in rows.values()),
                'mean_seconds': round(statistics.mean(r['seconds'] for r in rows.values()), 3),
                'verified_spans': sum(bool(r['verified_spans']) for r in rows.values())}
    transitions = {}
    for key in ('exact', 'schema_valid', 'logic_correct'):
        old = {k: score_one(r['raw_output'], r['reference'])[key] for k, r in baseline.items()}
        new = {k: score_one(r['raw_output'], r['reference'])[key] for k, r in candidate.items()}
        transitions[key] = {'gained': [k for k in old if new[k] and not old[k]],
                            'lost': [k for k in old if old[k] and not new[k]]}
    return {'v5_f': summary(baseline), 'v6_a_f': summary(candidate), 'paired': transitions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('baseline', 'candidate', 'out'):
        parser.add_argument('--' + key, type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.baseline, args.candidate)
    with args.out.open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)


if __name__ == '__main__':
    main()
