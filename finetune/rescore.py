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
            for p in preds:
                ref = refs.get(p['input'])
                if ref is None:
                    raise SystemExit(f'{pred_path}: input not found in {split}.jsonl')
                changed += ref != p['reference']
                p['reference'], p['score'] = ref, score_one(p['raw_output'], ref)
            speed = metrics['splits'][split].get('seconds_per_example')
            metrics['splits'][split] = {**aggregate([p['score'] for p in preds]), 'seconds_per_example': speed}
            pred_path.write_text(''.join(json.dumps(p, ensure_ascii=False) + '\n' for p in preds), encoding='utf-8')
            print(metrics_path.parent.name, split, 'references changed:', changed)
        metrics['rescored'] = True
        metrics_path.write_text(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    args = sys.argv[1:]
    data = pathlib.Path(args[args.index('--data') + 1]) if '--data' in args else ROOT / 'data/finetune'
    main(pathlib.Path(args[0] if args else 'results/finetune'), data)
