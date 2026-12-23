"""Compare conservative criterion checks on saved predictions without training."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.extraction.criterion_verification import verify_proposal
from finetune.metrics import aggregate, score_one
from finetune.schema import parse_output, validate_target


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def tags(score):
    result = [key for key in ('schema_valid', 'type', 'scope', 'mandatory', 'null_correct', 'logic_correct')
              if not score[key]]
    if score['core_tp'] < score['core_ref']:
        result.append('missing_core')
    if score['core_tp'] < score['core_pred']:
        result.append('extra_core')
    if score['atom_tp'] < score['core_tp']:
        result.append('qualifier_mismatch')
    return result


def compare(predictions, data, synthetic=False):
    sources = {}
    for i, row in enumerate(data):
        ident = f'synthetic-{i:03}' if synthetic else row['metadata']['id']
        if ident in sources:
            raise ValueError('Duplicate source ID')
        sources[ident] = row
    baseline, guarded, details, seen = [], [], [], set()
    for pred in predictions:
        ident = pred['id']
        if ident not in sources or ident in seen:
            raise ValueError('Unknown or duplicate prediction')
        seen.add(ident)
        row = sources[ident]
        reference = json.loads(row['messages'][-1]['content'])
        if reference != pred['reference']:
            raise ValueError('Reference mismatch')
        excerpt = row['messages'][1]['content'].removeprefix('Excerpt:\n')
        parsed = parse_output(pred['raw_output'])
        score = score_one(pred['raw_output'], reference)
        if parsed is None or validate_target(parsed):
            guarded_score, findings = score, {'requires_human_review': True, 'invalid_proposal': True}
        else:
            checked, findings = verify_proposal(parsed, excerpt)
            guarded_score = score_one(checked, reference)
        baseline.append(score)
        guarded.append(guarded_score)
        details.append({'id': ident, 'baseline_tags': tags(score), 'verification': findings,
                        'baseline_exact': score['exact'], 'guarded_exact': guarded_score['exact']})
    if seen != set(sources):
        raise ValueError('Incomplete prediction set')
    return {'baseline': aggregate(baseline), 'guarded': aggregate(guarded),
            'baseline_tags': dict(Counter(tag for row in details for tag in row['baseline_tags'])),
            'cases': details}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--predictions', type=Path, required=True)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--synthetic', action='store_true')
    args = parser.parse_args()
    result = compare(read_rows(args.predictions), read_rows(args.data), args.synthetic)
    with args.out.open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)
    print(json.dumps({key: result[key] for key in ('baseline', 'guarded', 'baseline_tags')}, indent=2))


if __name__ == '__main__':
    main()
