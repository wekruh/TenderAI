"""Score deterministic specialist checks on frozen V5 F predictions."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.extraction.specialist_checks import check_specialists
from finetune.metrics import aggregate, score_one
from finetune.schema import parse_output, validate_target
from scripts.compare_real_extraction import DEFAULT_DATA, read_rows
from scripts.summarize_v5_stage_ablation import load


def evaluate(predictions, sources):
    if set(predictions) != set(sources):
        raise ValueError('Case IDs differ')
    before, after, cases = [], [], {}
    flags = Counter()
    for key, row in predictions.items():
        raw, ref = row['raw_output'], row['reference']
        old = score_one(raw, ref)
        obj = parse_output(raw)
        info = {'findings': [], 'unresolved': False}
        if obj is not None and not validate_target(obj):
            guarded, info = check_specialists(obj, sources[key])
            if info['unresolved']:
                raw = json.dumps(guarded)
        new = score_one(raw, ref)
        category = obj.get('type', 'unknown') if obj else 'unknown'
        for f in info['findings']:
            for issue in f['issues']:
                flags[(category, issue)] += 1
        cases[key] = {'category': category, 'findings': info['findings'],
                      'unresolved': info['unresolved'], 'tp_delta': new['core_tp'] - old['core_tp'],
                      'pred_delta': new['core_pred'] - old['core_pred'],
                      'exact_gain': new['exact'] and not old['exact'],
                      'exact_loss': old['exact'] and not new['exact']}
        before.append(old)
        after.append(new)
    return {'baseline': aggregate(before), 'checked': aggregate(after), 'cases': cases,
            'flags': {str(k): v for k, v in flags.items()}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--predictions', type=Path, required=True)
    p.add_argument('--data', type=Path, default=DEFAULT_DATA)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    sources = {r['metadata']['id']: next(m['content'] for m in r['messages'] if m['role'] == 'user')
               for r in read_rows(a.data)}
    result = evaluate(load(a.predictions), sources)
    with a.out.open('x', encoding='utf8') as stream:
        json.dump(result, stream, indent=2)


if __name__ == '__main__':
    main()
