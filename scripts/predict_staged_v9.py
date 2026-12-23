"""Run the frozen CPU stages on archived candidates or source-only inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.staged_v9 import run


def rows(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sources', type=Path)
    p.add_argument('--data', type=Path)
    p.add_argument('--predictions', type=Path)
    p.add_argument('--synthetic', action='store_true')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    if bool(args.sources) == bool(args.data) or bool(args.data) != bool(args.predictions):
        p.error('Use --sources or both --data and --predictions')
    if args.sources:
        inputs = [(r['id'], r['text'], None, []) for r in rows(args.sources)]
    else:
        src = {}
        for i, r in enumerate(rows(args.data)):
            ident = f'synthetic-{i:03}' if args.synthetic else r['metadata']['id']
            src[ident] = next(m['content'] for m in r['messages'] if m['role'] == 'user').removeprefix('Excerpt:\n')
        predictions = rows(args.predictions)
        if len(predictions) != len(src) or {r['id'] for r in predictions} != set(src):
            raise ValueError('Prediction/source ID mismatch')
        inputs = [(r['id'], src[r['id']], r['raw_output'], r.get('verified_spans', [])) for r in predictions]
    if len({r[0] for r in inputs}) != len(inputs):
        raise ValueError('Duplicate IDs')
    with args.out.open('x', encoding='utf-8', newline='\n') as f:
        for ident, text, raw, spans in inputs:
            result = run(text, raw, spans)
            f.write(json.dumps({'id': ident, 'baseline_raw': raw, 'result': result}, ensure_ascii=False) + '\n')
    print(hashlib.sha256(args.out.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
