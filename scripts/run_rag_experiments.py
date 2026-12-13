"""Run the chunking, advanced-RAG, reranking and prompt comparisons on the evaluation set.

Prerequisites: python scripts/bootstrap.py (PDFs, database, both chunk indexes).
For --generate also: pip install -r requirements-model.txt (downloads Qwen2.5-1.5B on first use).

  python scripts/run_rag_experiments.py                 # retrieval comparisons only (minutes)
  python scripts/run_rag_experiments.py --generate      # + baseline vs advanced prompt (slow on CPU)
  python scripts/run_rag_experiments.py --scope --generate --gen-configs hybrid_parent_rerank_fixed,hybrid_parent_fixed_scoped
                                                        # + procedure-scoped retrieval; answers from two retrieval configs

Writes results/rag/: retrieval_summary.json, retrieval_per_case.jsonl,
generation_predictions.jsonl (with --generate), summary.md.
"""
import argparse
import json
import pathlib
import platform
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.evaluation.cases import load, validate
from core.evaluation.rag_experiments import (CONFIG_BY_NAME, aggregate_generation, generation_cases, markdown,
                                             retrieval_cases, run_retrieval, sanitize_result_value, score_answer,
                                             search_config)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--generate', action='store_true', help='also compare the two prompt configurations')
    ap.add_argument('--top', type=int, default=3, help='pages given to the generator')
    ap.add_argument('--out', default=str(ROOT / 'results/rag'))
    ap.add_argument('--scope', action='store_true', help='also run retrieval restricted to the procedure(s) each question names')
    ap.add_argument('--gen-configs', default='hybrid_parent_rerank_fixed',
                    help='comma-separated retrieval configurations that feed the generator (run 1 used hybrid_parent_rerank_fixed)')
    a = ap.parse_args()
    gen_configs = [x.strip() for x in a.gen_configs.split(',') if x.strip()]
    unknown = [x for x in gen_configs if x not in CONFIG_BY_NAME]
    if unknown:
        ap.error('unknown --gen-configs: ' + ', '.join(unknown))
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)

    cases = load()
    # structure only: quote-on-page mismatches are reported by scripts/validate_eval.py and must not block the experiments
    errors, warnings, report = validate(cases, check_pdfs=False)
    if errors:
        raise SystemExit('Evaluation set has errors; run python scripts/validate_eval.py\n' + '\n'.join(errors))
    from database.store import connect
    db = connect()
    if not db.execute('select count(*) from chunks').fetchone()[0]:
        raise SystemExit('No chunks in the database. Run: python scripts/bootstrap.py')
    from core.retrieval.search import Search
    search = Search()
    counts = {s: db.execute('select count(*) from chunks where strategy=?', (s,)).fetchone()[0] for s in ('fixed', 'section')}
    indexed = {s: bool(search.col.get(where={'strategy': s}, limit=1)['ids']) for s in counts}
    for strategy, ok in indexed.items():
        if not ok:
            print('Indexing', strategy, search.index(strategy), flush=True)

    rcases = retrieval_cases(cases)
    print(f'Retrieval: {len(rcases)} cases, scope comparison: {a.scope}', flush=True)
    summary, per_case = run_retrieval(search, rcases, scope=a.scope)
    (out / 'retrieval_summary.json').write_text(json.dumps(sanitize_result_value(summary), indent=2))
    (out / 'retrieval_per_case.jsonl').write_text(''.join(json.dumps(sanitize_result_value(r)) + '\n' for r in per_case))

    generation = None
    if a.generate:
        from core.generation.answer import document_names, generate_answer
        from core.models.local_model import LocalModel
        names = document_names()
        model = LocalModel(adapter=None).load()
        gcases = generation_cases(cases)
        preds, generation = [], {}
        for config in gen_configs:
            for prompt in ('baseline', 'advanced'):
                rows = []
                for i, c in enumerate(gcases, 1):
                    hits = search_config(search, c['question'], config, a.top, c.get('procedure_refs'))
                    start = time.time()
                    parsed = generate_answer(model, c['question'], hits, prompt)
                    s = score_answer(c, parsed, names)
                    rows.append(s)
                    preds.append({'config': config, 'prompt': prompt, 'id': c['id'], 'category': c['category'], 'question': c['question'],
                                  'expected_answer': c['expected_answer'], 'answer': parsed['answer'], 'raw': parsed['raw'],
                                  'citations': parsed['citations'], 'invalid_citations': parsed['invalid_citations'],
                                  'unsupported': parsed.get('unsupported'), 'insufficient': parsed.get('insufficient'),
                                  'retrieved': [[names.get(h['document_id'], h['document_id'][:12]), h['page']] for h in hits],
                                  'seconds': round(time.time() - start, 2), 'scores': s, 'manual_review': None})
                    print(f'{config} {prompt} {i}/{len(gcases)}', flush=True)
                generation[f'{config} · {prompt}'] = aggregate_generation(rows)
        (out / 'generation_predictions.jsonl').write_text(''.join(json.dumps(sanitize_result_value(p), ensure_ascii=False) + '\n' for p in preds), encoding='utf-8')

    meta = {'date': time.strftime('%Y-%m-%d'), 'evaluation cases': report['cases'],
            'human-verified cases': report['by_review_status'].get('human_verified', 0),
            'retrieval cases (with page evidence)': len(rcases), 'chunks indexed': counts,
            'generation retrieval configs': ', '.join(gen_configs) if a.generate else '–',
            'python': platform.python_version(), 'machine': platform.platform()}
    md = markdown(summary, generation, meta)
    if report['by_review_status'].get('human_verified', 0) < 20:
        md += '\n**Preliminary:** fewer than 20 evaluation cases are human-verified.\n'
    (out / 'summary.md').write_text(md, encoding='utf-8')
    print(md)


if __name__ == '__main__':
    main()
