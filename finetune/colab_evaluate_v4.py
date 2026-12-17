"""Compare base and a V4 extraction adapter on synthetic data using one CUDA model."""
import argparse
import hashlib
import json
import pathlib
import sys
import time
from contextlib import nullcontext

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.compare import table
from finetune.evaluate import generate, load
from finetune.metrics import aggregate, score_one
from finetune.schema import parse_output, validate_target


def read_synthetic(path):
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    if not rows:
        raise ValueError('Empty evaluation data')
    for row in rows:
        if not row.get('metadata', {}).get('origin', '').startswith('synthetic'):
            raise ValueError('Only synthetic examples are allowed')
        if validate_target(json.loads(row['messages'][-1]['content'])):
            raise ValueError('Invalid reference schema')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', required=True, help='Local pinned model snapshot')
    parser.add_argument('--adapter', type=pathlib.Path, required=True)
    parser.add_argument('--data', type=pathlib.Path, default=ROOT / 'data/finetune/v4')
    parser.add_argument('--split', choices=['valid', 'test_synthetic'], default='test_synthetic')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--out', type=pathlib.Path, required=True, help='New output directory')
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be positive')
    if not (args.adapter / 'adapter_config.json').is_file():
        parser.error('Adapter configuration missing')
    data_file = args.data / (args.split + '.jsonl')
    rows = read_synthetic(data_file)[:args.limit]

    import torch
    if not torch.cuda.is_available():
        parser.error('CUDA is required for 4-bit evaluation')
    args.out.mkdir(parents=True, exist_ok=False)
    tok, model = load(args.model, str(args.adapter), four_bit=True)
    for label in ('base', 'finetuned'):
        folder = args.out / label
        folder.mkdir()
        scores, predictions = [], []
        start = time.monotonic()
        with model.disable_adapter() if label == 'base' else nullcontext():
            for i, row in enumerate(rows):
                raw = generate(tok, model, [row['messages'][:-1]], max_new_tokens=256)[0]
                ref = json.loads(row['messages'][-1]['content'])
                score = score_one(raw, ref)
                scores.append(score)
                predictions.append({'input': row['messages'][1]['content'], 'reference': ref,
                                    'raw_output': raw, 'parsed': parse_output(raw),
                                    'score': score, 'metadata': row['metadata']})
                print(label, i + 1, '/', len(rows), flush=True)
        metrics = aggregate(scores)
        metrics['seconds_per_example'] = round((time.monotonic() - start) / len(rows), 3)
        summary = {'tag': label, 'model': args.model, 'adapter': str(args.adapter),
                   'quantization': '4-bit NF4', 'decoding': 'greedy', 'max_new_tokens': 256,
                   'data_sha256': hashlib.sha256(data_file.read_bytes()).hexdigest(),
                   'limit': args.limit, 'splits': {args.split: metrics}}
        (folder / 'metrics.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
        (folder / f'{args.split}_predictions.jsonl').write_text(
            ''.join(json.dumps(p, ensure_ascii=False) + '\n' for p in predictions), encoding='utf-8'
        )
    comparison = table(args.out, ['base', 'finetuned'])
    (args.out / 'comparison.md').write_text(comparison, encoding='utf-8')
    print(comparison)


if __name__ == '__main__':
    main()
