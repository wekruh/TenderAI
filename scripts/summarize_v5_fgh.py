"""Compare frozen F–H predictions with A and E without rescoring changes."""
import argparse
import json
import statistics
from pathlib import Path

def read(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def compare(root):
    def rows(folder):
        data = read(root / folder / 'predictions.jsonl')
        indexed = {r['id']: r for r in data}
        if len(indexed) != len(data):
            raise ValueError(f'{folder}: duplicate IDs')
        return indexed

    a, e = rows('phase2-A'), rows('phase2-E')
    results = {}
    for method in 'FGH':
        current = rows(f'phase3-{method}')
        if set(current) != set(a) or set(e) != set(a):
            raise ValueError(f'{method}: ID mismatch')
        if any(current[k]['reference'] != a[k]['reference'] or
               e[k]['reference'] != a[k]['reference'] for k in a):
            raise ValueError(f'{method}: reference mismatch')
        transitions = {}
        for label, baseline in [('A', a), ('E', e)]:
            transitions[label] = {}
            for metric in ('exact', 'schema_valid', 'logic_correct'):
                transitions[label][metric] = {
                    'gained': [k for k in a if current[k]['score'][metric] and not baseline[k]['score'][metric]],
                    'lost': [k for k in a if baseline[k]['score'][metric] and not current[k]['score'][metric]],
                }
        values = list(current.values())
        results[method] = {
            'n': len(values), 'paired': transitions,
            'core_counts': {key: sum(r['score'][key] for r in values)
                            for key in ('core_tp', 'core_pred', 'core_ref')},
            'strict_json': sum(r['strict_json'] for r in values),
            'same_identification_as_E': sum(current[k]['identify_raw'] == e[k]['identify_raw'] for k in a),
            'verified_spans': sum(bool(r['verified_spans']) for r in values),
            'mean_seconds': round(statistics.mean(r['seconds'] for r in values), 3),
            'mean_output_tokens': round(statistics.mean(r['tokens']['output'] for r in values), 2),
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.root)
    with args.out.open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)


if __name__ == '__main__':
    main()
