"""Rescore archived predictions without altering references or running models."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.metrics import aggregate, score_one
from finetune.metrics_v2 import score_v2


def read(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--archive', action='append', default=[], metavar='NAME=PATH')
    parser.add_argument('--blind', type=Path)
    parser.add_argument('--mapping', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    rows = read(args.baseline)
    refs = {r['id']: r['reference'] for r in rows}
    if not rows or len(refs) != len(rows):
        parser.error('Duplicate or empty baseline')
    archives = {'baseline': args.baseline}
    for item in args.archive:
        name, path = item.split('=', 1)
        if name in archives:
            parser.error('Duplicate archive name')
        archives[name] = Path(path)
    results = {}
    for name, path in archives.items():
        data = read(path)
        indexed = {r['id']: r for r in data}
        if len(indexed) != len(data) or indexed.keys() != refs.keys():
            raise ValueError('Case IDs differ')
        if any(indexed[k]['reference'] != refs[k] for k in refs):
            raise ValueError('Reference mismatch')
        results[name] = [(k, indexed[k]['raw_output']) for k in refs]
    if bool(args.blind) != bool(args.mapping):
        parser.error('Blind predictions require mapping')
    if args.blind:
        mapping = json.loads(args.mapping.read_text(encoding='utf-8'))
        data = read(args.blind)
        blind = {mapping[r['id']]: r['prediction'] for r in data}
        if len(blind) != len(data) or blind.keys() != refs.keys():
            raise ValueError('Blind case IDs differ')
        results['blind'] = list(blind.items())
    report = {}
    for name, predictions in results.items():
        cases = {k: {'v1': score_one(p, refs[k]), 'v2': score_v2(p, refs[k])}
                 for k, p in predictions}
        report[name] = {
            'v1': aggregate([v['v1'] for v in cases.values()]),
            'v2': aggregate([v['v2'] for v in cases.values()]),
            'changed_exact': [k for k, v in cases.items() if v['v1']['exact'] != v['v2']['exact']],
            'cases': cases,
        }
    report['input_sha256'] = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in archives.items()}
    if args.blind:
        report['input_sha256']['blind'] = hashlib.sha256(args.blind.read_bytes()).hexdigest()
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: {m: v[m] for m in ('v1', 'v2', 'changed_exact')}
                      for k, v in report.items() if k != 'input_sha256'}, indent=2))


if __name__ == '__main__':
    main()
