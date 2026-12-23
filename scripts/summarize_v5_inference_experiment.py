"""Summarize frozen V5 experiments without changing their scoring."""
import argparse
import json
import statistics
from pathlib import Path


def read(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def summarize(root, baseline):
    saved = {r['id']: r for r in read(baseline) if r['model'] == 'v5'}
    result = {}
    reference_rows = None
    for method in 'ABCDE':
        rows = read(root / f'phase2-{method}' / 'predictions.jsonl')
        by_id = {r['id']: r for r in rows}
        if len(by_id) != len(rows) or set(by_id) != set(saved):
            raise ValueError(f'{method}: missing or duplicate IDs')
        if any(by_id[k]['reference'] != saved[k]['reference'] for k in saved):
            raise ValueError(f'{method}: reference mismatch')
        if reference_rows is None:
            reference_rows = by_id
        scores = [r['score'] for r in rows]
        transitions = {}
        for key in ('exact', 'schema_valid', 'logic_correct'):
            transitions[key] = {
                'gained': [k for k in saved if not reference_rows[k]['score'][key] and by_id[k]['score'][key]],
                'lost': [k for k in saved if reference_rows[k]['score'][key] and not by_id[k]['score'][key]],
            }
        counts = {key: sum(s[key] for s in scores) for key in ('core_tp', 'core_pred', 'core_ref')}
        result[method] = {
            'n': len(rows), 'core_counts': counts,
            'strict_json': sum(r['strict_json'] for r in rows),
            'mean_seconds': round(statistics.mean(r['seconds'] for r in rows), 3),
            'mean_output_tokens': round(statistics.mean(r['tokens']['output'] for r in rows), 2),
            'paired_vs_A': transitions,
            'saved_raw_matches': sum(by_id[k]['raw_output'] == saved[k]['raw_output'] for k in saved),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    with args.out.open('x', encoding='utf-8') as out:
        json.dump(summarize(args.root, args.baseline), out, indent=2)


if __name__ == '__main__':
    main()
