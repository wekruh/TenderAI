"""Re-score saved RAG answers without running the model again.

The Kaggle run of 2026-12-10 scored citations leniently: a citation whose document name was not
parsed (models wrote {"id": "EuroHPC_admin_page_17"}) was matched on the page number alone. This
script re-parses the saved raw outputs with the current parser and the strict rule (a citation must
name a retrieved document and page) and writes a second table next to the original one.

Usage: python scripts/rescore_rag_generation.py [results/rag]
Writes <dir>/generation_rescored.json and appends a section to <dir>/summary.md.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.evaluation.cases import load
from core.evaluation.rag_experiments import aggregate_generation, score_answer
from core.generation.answer import _canonical_document, parse_answer

MARK = '## Prompt configurations, re-scored (strict citations)'


def rescore(rows, cases):
    out = []
    for r in rows:
        case = cases[r['id']]
        gold = [(ev['document'], ev['page']) for ev in case.get('evidence') or []]
        retrieved = {(_canonical_document(d), int(p)) for d, p in r['retrieved']}
        parsed = parse_answer(r['raw'], r['prompt'])
        ok = [(d, p) for d, p in parsed['citations'] if d and (_canonical_document(d), p) in retrieved]
        parsed['valid_citations'] = ok
        parsed['invalid_citations'] = [c for c in parsed['citations'] if c not in ok]
        scores = score_answer({**case, 'gold': gold}, parsed, {d: d for d, _ in gold})
        out.append({'id': r['id'], 'config': r.get('config', 'hybrid_parent_rerank_fixed'), 'prompt': r['prompt'], 'citations': parsed['citations'],
                    'invalid_citations': parsed['invalid_citations'], 'scores': scores, 'scores_original': r['scores']})
    return out


def table(rescored):
    metrics = ['answer_point_coverage', 'cites_gold_page', 'unsupported_citation_rate', 'insufficient_handling', 'json_valid', 'hidden_by_support_check']
    lines = [MARK, '', 'Same saved outputs; citations must name a retrieved document and page.', '',
             '| Prompt | n | ' + ' | '.join(metrics) + ' |', '|---|---:|' + '---:|' * len(metrics)]
    groups = sorted({(r['config'], r['prompt']) for r in rescored}, key=lambda g: (g[0], g[1] != 'baseline'))
    for config, prompt in groups:
        agg = aggregate_generation([r['scores'] for r in rescored if (r['config'], r['prompt']) == (config, prompt)])
        label = prompt if len({g[0] for g in groups}) == 1 else f'{config} · {prompt}'
        lines.append(f'| {label} | {agg["n"]} | ' + ' | '.join('–' if agg[m] is None else f'{agg[m]:.3f}' for m in metrics) + ' |')
    return '\n'.join(lines) + '\n'


def main(folder):
    folder = pathlib.Path(folder)
    rows = [json.loads(l) for l in (folder / 'generation_predictions.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    cases = {c['id']: c for c in load()}
    rescored = rescore(rows, cases)
    (folder / 'generation_rescored.json').write_text(json.dumps(rescored, ensure_ascii=False, indent=1), encoding='utf-8')
    md = table(rescored)
    summary = folder / 'summary.md'
    text = summary.read_text(encoding='utf-8')
    text = text.split(MARK)[0].rstrip() + '\n\n' + md
    summary.write_text(text, encoding='utf-8')
    print(md)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'results/rag')
