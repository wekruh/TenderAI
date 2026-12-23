"""Compare two unreviewed UK passes and prepare a local human review queue."""
import argparse
import json
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from scripts.local_review_ui import ROOT, resource_check
from scripts.uk_review_ui import load_uk_candidates, read_rows, validate_review


def atomic_targets(target):
    """Split conjunctions only. Alternatives and negations stay intact."""
    def leaves(expr):
        if expr.get('op') == 'and':
            for child in expr['args']:
                yield from leaves(child)
        else:
            yield expr
    for expr in leaves(target['expression']):
        yield {**target, 'expression': expr}


def index_pass(path, sources):
    result = {}
    for row in read_rows(path):
        ident = row.get('id')
        if (ident not in sources or ident in result or row.get('source') != sources[ident]['source']
                or row.get('human_reviewed') is not False or row.get('training_approved') is not False):
            raise ValueError('Pass identity, source or review state mismatch')
        value = {k: row[k] for k in ('disposition', 'targets')}
        validate_review(value, sources[ident]['text'], 'edited')
        targets = {}
        for t in row['targets']:
            for target in atomic_targets(t['target']):
                key = json.dumps(target, sort_keys=True)
                targets[key] = {'target': target, 'evidence': t['evidence']}
        result[ident] = targets
    if set(result) != set(sources):
        raise ValueError('Each pass must cover the full source manifest')
    return result


def choose(sources, a, b, limit):
    common = {i: set(a[i]) & set(b[i]) for i in sources}
    candidates = []
    for ident, keys in common.items():
        if not keys:
            continue
        text = sources[ident]['text']
        # These phrases need additional interpretation that the schema may not represent.
        if re.search(r'\b(liquidity ratio|specific.{0,12}turnover|maximum of twice|net current assets)\b', text, re.I):
            continue
        targets = [min((a[ident][k], b[ident][k]), key=lambda t: len(t['evidence'])) for k in sorted(keys)]
        types = tuple(sorted({t['target']['type'] for t in targets}))
        if 'financial_ratio' in types and re.search(r'\b(year|years)\b', text, re.I):
            continue  # current_ratio cannot express the period
        if 'past_projects' in types and re.search(
                r'\b(references|complexity|minimum project value|similar value|comparable.{0,20}value|value, size|similar products to other)\b', text, re.I):
            continue  # additional conditions need a separate review
        risk = len(re.findall(r'\b(if|unless|except|where|lot|however|consortium)\b', text, re.I))
        candidates.append((ident, targets, types, risk))
    used, selected = Counter(), []
    def normalized(ident):
        return re.sub(r'\d+(?:[.,]\d+)*', '#', sources[ident]['text'].casefold())
    while candidates and len(selected) < limit:
        item = min(candidates, key=lambda r: (sum(used[t] for t in r[2]) / len(r[2]), r[3],
                                               len(sources[r[0]]['text']), r[0]))
        candidates.remove(item)
        ident, targets, types, risk = item
        if any(SequenceMatcher(None, normalized(ident), normalized(old)).ratio() >= .90 for old, _ in selected):
            continue
        selected.append((ident, targets))
        used.update(types)
    return common, selected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('sources', 'pass-a', 'pass-b', 'out-sources', 'out-suggestions'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--limit', type=int, default=24)
    args = p.parse_args()
    if not 1 <= args.limit <= 30 or any(x.resolve().is_relative_to(ROOT) for x in (args.out_sources, args.out_suggestions)):
        p.error('Use external output paths and a limit from 1 to 30')
    resource_check(args.out_sources.parent)
    resource_check(args.out_suggestions.parent)
    load_uk_candidates(args.sources)
    sources = {r['id']: r for r in read_rows(args.sources)}
    a, b = index_pass(args.pass_a, sources), index_pass(args.pass_b, sources)
    common, selected = choose(sources, a, b, args.limit)
    with args.out_sources.open('x', encoding='utf8') as sf, args.out_suggestions.open('x', encoding='utf8') as tf:
        for ident, targets in selected:
            source = sources[ident]
            sf.write(json.dumps(source, ensure_ascii=False) + '\n')
            suggestion = dict(id=ident, source=source['source'], disposition='partial', targets=targets,
                              notes='Both AI passes proposed these conditions. Check all source context and rights.',
                              human_reviewed=False, training_approved=False)
            tf.write(json.dumps(suggestion, ensure_ascii=False) + '\n')
    print(json.dumps(dict(sources=len(sources), sources_with_common_target=sum(bool(v) for v in common.values()),
                          common_targets=sum(map(len, common.values())), selected=len(selected))))


if __name__ == '__main__':
    main()
