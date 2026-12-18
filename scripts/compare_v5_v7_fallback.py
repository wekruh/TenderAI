"""Evaluate a frozen source-only V5/V7 disagreement fallback on saved outputs."""
import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.metrics import aggregate, score_one
from finetune.schema import parse_output, validate_target


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return Decimal(str(value))


def source_numbers(text):
    values = set()
    for token in re.findall(r'(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?(?![\w.])', text):
        try:
            values.add(Decimal(token.replace(',', '')))
        except InvalidOperation:
            pass
    return values


def numeric_values(expr):
    if not isinstance(expr, dict):
        return []
    if expr.get('op') in ('and', 'or'):
        return [v for arg in expr.get('args', []) for v in numeric_values(arg)]
    if expr.get('op') == 'not':
        return numeric_values(expr.get('arg'))
    v = number(expr.get('value'))
    return [] if v is None else [v]


def route(source, old_raw, new_raw):
    """Switch only when V5 has an absent numeric value and V7 numbers all occur."""
    old, new = parse_output(old_raw), parse_output(new_raw)
    if not old or not new or validate_target(old) or validate_target(new):
        return False
    a = numeric_values(old['expression'])
    b = numeric_values(new['expression'])
    present = source_numbers(source)
    return bool(a and b and any(v not in present for v in a) and all(v in present for v in b))


def compare(old, new, sources):
    if set(old) != set(new) or set(old) != set(sources):
        raise ValueError('Case IDs differ')
    results, switches = [], []
    exact = Counter()
    core_overlap = Counter()
    before, after = [], []
    for key in old:
        a, b = old[key], new[key]
        if a['reference'] != b['reference']:
            raise ValueError('Reference mismatch')
        sa = score_one(a['raw_output'], a['reference'])
        sb = score_one(b['raw_output'], b['reference'])
        exact[(sa['exact'], sb['exact'])] += 1
        core_overlap[(sa['core_tp'], sb['core_tp'])] += 1
        use_new = route(sources[key], a['raw_output'], b['raw_output'])
        if use_new:
            switches.append(key)
        before.append(sa)
        after.append(sb if use_new else sa)
    gains = sum(not a['exact'] and b['exact'] for a, b in zip(before, after))
    losses = sum(a['exact'] and not b['exact'] for a, b in zip(before, after))
    return {'baseline': aggregate(before), 'fallback': aggregate(after),
            'switched_ids': switches, 'exact_gains': gains, 'exact_losses': losses,
            'exact_overlap': {str(k): v for k, v in exact.items()},
            'core_tp_overlap': {str(k): v for k, v in core_overlap.items()}}


def main():
    from scripts.summarize_v5_stage_ablation import load
    from scripts.compare_real_extraction import read_rows, DEFAULT_DATA
    p = argparse.ArgumentParser()
    for key in ('v5', 'v7', 'out'):
        p.add_argument('--' + key, type=Path, required=True)
    p.add_argument('--data', type=Path, default=DEFAULT_DATA)
    args = p.parse_args()
    sources = {r['metadata']['id']: next(m['content'] for m in r['messages'] if m['role'] == 'user')
               for r in read_rows(args.data)}
    result = compare(load(args.v5), load(args.v7), sources)
    with args.out.open('x', encoding='utf8') as out:
        json.dump(result, out, indent=2)


if __name__ == '__main__':
    main()
