"""Retrieval comparison with the app's settings on the 19 retrieval questions.

Runs the current search code, one configuration per row, and writes:
  results/retrieval/app_settings.json            one row per configuration + the tried BGE block
  results/retrieval/app_settings_per_case.jsonl  page ranking per question and configuration

Settings: k=5, the question's selected procedure as the search scope, CPU, and the local
index. The index is read from --state (a folder with data/processed/tenderai.sqlite and
data/processed/chroma), defaulting to this repository's data/processed.

The models must be in the local Hugging Face cache; the script never downloads them
(HF_HUB_OFFLINE and TRANSFORMERS_OFFLINE are set to 1 unless already set).

The 19 questions were used while the search was being improved, so these are development
numbers, not a held-out estimate.
"""
import argparse
import json
import os
import pathlib
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / 'results' / 'retrieval'
DATE = '2026-12-22'
K = 5

# Measured earlier with the same questions, settings and index in a separate check.
# Copied as data: this script does not rerun these two rows.
TRIED_MODELS = {
    'note': ('Tried in a separate check, not in the app. Each model replaced the order or was fused with '
             'the search rank (same k=5, focus and procedure scope). The script does not rerun them.'),
    'model_checked_on': DATE,
    'device': 'cpu',
    'rows': [
        {'model': 'BAAI/bge-reranker-base', 'revision': '2cfc18c9415c912f9d8155881c133215df768a70',
         'row': 'BGE-base, replaces the order', 'recall@1': 0.5526, 'recall@3': 0.7632, 'recall@5': 0.8684,
         'mrr@5': 0.693, 'median_seconds': 2.736, 'n': 19},
        {'model': 'BAAI/bge-reranker-base', 'revision': '2cfc18c9415c912f9d8155881c133215df768a70',
         'row': 'BGE-base, fused with the search rank', 'recall@1': 0.6579, 'recall@3': 0.8684,
         'recall@5': 0.9474, 'mrr@5': 0.7851, 'median_seconds': 3.06, 'n': 19},
    ],
}

# Rows with criterion focus must reproduce these values (R@3, R@5, MRR@5) before the file is written.
EXPECTED_FOCUS_ROWS = {
    'focus_no_reranker': (0.9474, 1.0, 0.8553),
    'reranker_replaces_order': (0.8684, 0.9211, 0.7412),
    'app_default_fused': (0.9474, 0.9474, 0.8421),
}

BASE = dict(strategy='fixed', hybrid=True, parent=True, focus=True)
ROWS = [
    ('dense_fixed', 'Dense search, fixed chunks',
     dict(strategy='fixed', hybrid=False, parent=False, focus=False, rerank=False)),
    ('dense_section', 'Dense search, section chunks',
     dict(strategy='section', hybrid=False, parent=False, focus=False, rerank=False)),
    ('hybrid_fixed', 'Hybrid search, fixed chunks',
     dict(strategy='fixed', hybrid=True, parent=False, focus=False, rerank=False)),
    ('hybrid_parent', 'Hybrid + parent page',
     dict(strategy='fixed', hybrid=True, parent=True, focus=False, rerank=False)),
    ('focus_no_reranker', 'Hybrid + parent + criterion focus (no reranker)',
     dict(BASE, rerank=False)),
    ('reranker_replaces_order', 'Reranker only (replaces the search order)',
     dict(BASE, rerank=True, rerank_mode='replace')),
    ('app_default_fused', 'Reranker fused with the search rank (app default, final)',
     dict(BASE, rerank=True, rerank_mode='fuse')),
]


def _use_state(state):
    """Point the search module at another index folder (same patch as the offline demo launcher)."""
    import core.retrieval.search as search
    import database.store as store
    database = state / 'data' / 'processed' / 'tenderai.sqlite'
    search.ROOT = state
    search.connect = lambda: store.connect(database)


def _package_version(name):
    from importlib import metadata
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _round(value):
    return round(value, 4)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--state', type=pathlib.Path, default=None,
                        help='Folder with data/processed/tenderai.sqlite and chroma. Default: this repository.')
    parser.add_argument('--check-only', action='store_true',
                        help='Compute and compare with the expected values, but do not write results.')
    args = parser.parse_args()

    os.environ.setdefault('HF_HUB_OFFLINE', '1')
    os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')
    os.environ['CUDA_VISIBLE_DEVICES'] = '-1'  # CPU for every model, as in the measured run
    sys.path.insert(0, str(ROOT))

    import core.retrieval.search as search
    from core.evaluation import rag_experiments as R
    from core.evaluation.cases import load
    from sentence_transformers import CrossEncoder

    state = (args.state or ROOT).resolve()
    for required in ('data/processed/tenderai.sqlite', 'data/processed/chroma/chroma.sqlite3'):
        if not (state / required).is_file():
            raise SystemExit(f'Index missing: {required} is not in the --state folder. '
                             'Build the index first or pass --state.')
    if state != ROOT:
        _use_state(state)
    cases = R.retrieval_cases(load())
    if len(cases) != 19:
        raise SystemExit(f'Expected 19 retrieval questions, found {len(cases)}')

    engine = search.Search()
    engine._cross = CrossEncoder(search.RERANK, device='cpu')
    rows, per_case = [], []
    for key, label, options in ROWS:
        def run(case):
            procedures = list(case.get('procedure_refs') or [])
            started = time.perf_counter()
            hits = engine.search(case['question'], k=K, procedure_ids=procedures, **options)
            return hits, time.perf_counter() - started

        run(cases[0])  # untimed warm-up
        seconds, metrics = [], []
        for case in cases:
            hits, elapsed = run(case)
            pages = R.unique_pages(hits)[:K]
            score = R.score_ranking(pages, case['gold'])
            seconds.append(elapsed)
            metrics.append(score)
            per_case.append({
                'config': key, 'id': case['id'], 'question': case['question'],
                'pages': [[doc[:12], page] for doc, page in pages],
                'gold': [[doc[:12], page] for doc, page in sorted(case['gold'])],
                'recall@1': _round(score['recall@1']), 'recall@3': _round(score['recall@3']),
                'recall@5': _round(score['recall@5']), 'mrr@5': _round(score['mrr@5']),
                'seconds': round(elapsed, 3),
            })
        mean = {m: statistics.mean(s[m] for s in metrics) for m in ('recall@1', 'recall@3', 'recall@5', 'mrr@5')}
        rows.append({'id': key, 'label': label, 'recall@1': _round(mean['recall@1']),
                     'recall@3': _round(mean['recall@3']), 'recall@5': _round(mean['recall@5']),
                     'mrr@5': _round(mean['mrr@5']), 'median_seconds': round(statistics.median(seconds), 3),
                     'n': len(cases)})
        print(f"{key}: R@1 {rows[-1]['recall@1']} R@3 {rows[-1]['recall@3']} "
              f"R@5 {rows[-1]['recall@5']} MRR@5 {rows[-1]['mrr@5']} median {rows[-1]['median_seconds']} s",
              flush=True)

    by_id = {row['id']: row for row in rows}
    mismatches = []
    for key, (r3, r5, mrr) in EXPECTED_FOCUS_ROWS.items():
        got = (by_id[key]['recall@3'], by_id[key]['recall@5'], by_id[key]['mrr@5'])
        if got != (r3, r5, mrr):
            mismatches.append(f'{key}: expected R@3/R@5/MRR@5 {r3}/{r5}/{mrr}, got {got[0]}/{got[1]}/{got[2]}')
    if mismatches:
        print('Stop: the focus rows do not reproduce the recorded values; nothing was written.', file=sys.stderr)
        for line in mismatches:
            print('  ' + line, file=sys.stderr)
        return 1
    if args.check_only:
        print('Check passed; no files written.')
        return 0

    document = {
        'date': DATE,
        'note': ('These 19 questions were used while the search was being improved, so these are '
                 'development numbers, not a held-out estimate.'),
        'questions': len(cases),
        'settings': {'k': K, 'scope': 'selected procedure of each question', 'focus_rows': 'criterion focus on',
                     'metrics': 'Recall@1, Recall@3, Recall@5 and MRR@5 over unique pages in the top five'},
        'device': 'cpu',
        'models': {'embedding': search.MODEL, 'reranker': search.RERANK,
                   'reranker_max_tokens': 512,
                   'sentence_transformers': _package_version('sentence-transformers')},
        'rows': rows,
        'tried_models': TRIED_MODELS,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / 'app_settings.json').write_text(json.dumps(document, indent=2, ensure_ascii=False) + '\n',
                                               encoding='utf-8')
    with (OUT_DIR / 'app_settings_per_case.jsonl').open('w', encoding='utf-8') as handle:
        for record in per_case:
            handle.write(json.dumps(record, ensure_ascii=False) + '\n')
    print('Wrote results/retrieval/app_settings.json and app_settings_per_case.jsonl')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
