"""Replay an optional, narrowly grounded null-only fallback without loading models."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.schema import parse_output, validate_target
from scripts.compare_v5_v7_fallback import route, source_numbers


def null_route(source, old_raw, new_raw):
    """Accept only an explicit English minimum count of similar projects."""
    old, new = parse_output(old_raw), parse_output(new_raw)
    if not old or not new or validate_target(old) or validate_target(new):
        return False
    if old['expression'] is not None or any(old[k] != new[k] for k in ('type', 'scope', 'mandatory')):
        return False
    if (new['type'], new['scope'], new['mandatory']) != ('past_projects', 'company', 'mandatory'):
        return False
    expr = new['expression']
    if not isinstance(expr, dict) or set(expr) != {'op', 'field', 'value'}:
        return False
    if expr['field'] != 'similar_projects' or type(expr['value']) is not int or expr['value'] <= 0:
        return False
    if expr['op'] not in ('ge', 'gt') or len(source_numbers(source)) != 1:
        return False
    comparison = 'at least' if expr['op'] == 'ge' else 'more than'
    pattern = (rf'(?:the\s+)?(?:tenderer|bidder|economic operator|contractor)\s+'
               rf'(?:shall|must)\s+have(?:\s+(?:completed|carried out))?\s+'
               rf'{comparison}\s+{expr["value"]}\s+(?:similar|comparable|relevant)\s+projects?\s*\.?')
    return bool(re.fullmatch(pattern, source.strip(), re.I))


def replay(sources, old, new):
    if not sources or set(sources) != set(old) or set(old) != set(new):
        raise ValueError('Case IDs differ or are empty')
    cases = []
    for key, source in sources.items():
        a, b = old[key], new[key]
        switched = null_route(source, a, b)
        reason = 'grounded_null' if switched else ('numeric' if route(source, a, b) else 'keep_v5')
        cases.append({'id': key, 'route': reason})
    return cases


def development_replay(data, old, new):
    """Score only matching human-verified real development references."""
    from scripts.compare_real_extraction import load_references, read_rows
    from finetune.metrics import aggregate, score_one
    references = load_references(data)
    rows = read_rows(data)
    sources = {}
    for r in rows:
        content = next(m['content'] for m in r['messages'] if m['role'] == 'user')
        # Remove only the dataset's fixed prompt wrapper before matching source text.
        sources[r['metadata']['id']] = content.removeprefix('Excerpt:\n')
    if set(references) != set(old) or set(old) != set(new):
        raise ValueError('Development case IDs differ')
    if any(old[k]['reference'] != references[k]['reference'] or new[k]['reference'] != references[k]['reference']
           for k in references):
        raise ValueError('Development references differ')
    cases = replay(sources, {k: r['raw_output'] for k, r in old.items()},
                   {k: r['raw_output'] for k, r in new.items()})
    baseline, existing, optional = [], [], []
    for case in cases:
        k = case['id']
        ref = references[k]['reference']
        a, b = score_one(old[k]['raw_output'], ref), score_one(new[k]['raw_output'], ref)
        baseline.append(a)
        existing.append(b if case['route'] == 'numeric' else a)
        optional.append(b if case['route'] != 'keep_v5' else a)
    return {'cases': cases, 'v5': aggregate(baseline), 'existing': aggregate(existing),
            'optional': aggregate(optional)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    inputs = p.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--sources', type=Path, help='JSONL with id and text')
    inputs.add_argument('--development-data', type=Path, help='Human-verified real dataset JSONL')
    p.add_argument('--v5', type=Path, required=True)
    p.add_argument('--v7', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    def load(path, field):
        rows = [json.loads(s) for s in path.read_text(encoding='utf-8-sig').splitlines() if s.strip()]
        result = {r['id']: r[field] for r in rows}
        if len(result) != len(rows):
            raise ValueError('Duplicate IDs')
        return result
    if args.development_data:
        from scripts.summarize_v5_stage_ablation import load as load_predictions
        cases = development_replay(args.development_data, load_predictions(args.v5), load_predictions(args.v7))
    else:
        cases = replay(load(args.sources, 'text'), load(args.v5, 'raw_output'), load(args.v7, 'raw_output'))
    with args.out.open('x', encoding='utf8') as f:
        json.dump(cases, f, indent=2)


if __name__ == '__main__':
    main()
