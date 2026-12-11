"""Re-score saved predictions without a GPU (after a metric change or a documented label correction).

References are taken from the current data files (matched by input text), so label
corrections apply equally to every model. Usage:
  python finetune/rescore.py results/finetune [--data data/finetune]
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.metrics import aggregate, score_one


def main(results, data):
    exclusions_path = data / 'excluded_real.json'
    exclusions = json.loads(exclusions_path.read_text(encoding='utf-8')).get('excluded', [])
    excluded_by_id = {entry['id']: entry for entry in exclusions}
    excluded_by_excerpt = {entry['excerpt']: entry for entry in exclusions if entry.get('excerpt')}
    for metrics_path in sorted(results.glob('*/metrics.json')):
        metrics = json.loads(metrics_path.read_text())
        for split in list(metrics['splits']):
            refs = {}
            for line in (data / f'{split}.jsonl').read_text(encoding='utf-8').splitlines():
                row = json.loads(line)
                refs[row['messages'][1]['content']] = json.loads(row['messages'][-1]['content'])
            pred_path = metrics_path.parent / f'{split}_predictions.jsonl'
            preds = [json.loads(l) for l in pred_path.read_text(encoding='utf-8').splitlines() if l.strip()]
            changed = 0
            excluded = 0
            kept = []
            for p in preds:
                ref = refs.get(p['input'])
                if ref is None:
                    meta = p.get('metadata') or {}
                    exclusion = excluded_by_id.get(p.get('id') or meta.get('id')) or excluded_by_excerpt.get(p['input'])
                    if exclusion is None:
                        raise SystemExit(f"Unmatched prediction input in {pred_path}: {p['input']!r}")
                    p['excluded'] = True
                    excluded += 1
                    kept.append(p)
                    continue
                p.pop('excluded', None)
                changed += ref != p['reference']
                p['reference'], p['score'] = ref, score_one(p['raw_output'], ref)
                kept.append(p)
            speed = metrics['splits'][split].get('seconds_per_example')
            metrics['splits'][split] = {**aggregate([p['score'] for p in kept if not p.get('excluded')]), 'seconds_per_example': speed}
            if excluded:
                metrics['splits'][split]['excluded_prediction_rows'] = excluded
            pred_path.write_text(''.join(json.dumps(p, ensure_ascii=False) + '\n' for p in kept), encoding='utf-8')
            print(metrics_path.parent.name, split, 'references changed:', changed, 'prediction rows excluded:', excluded)
        metrics['rescored'] = True
        metrics_path.write_text(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    args = sys.argv[1:]
    data = pathlib.Path(args[args.index('--data') + 1]) if '--data' in args else ROOT / 'data/finetune'
    main(pathlib.Path(args[0] if args else 'results/finetune'), data)
