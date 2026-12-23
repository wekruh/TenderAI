"""CPU-only page fusion comparison on the existing natural QA protocol."""
import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.retrieval.experimental_ranker import ExperimentalRanker, tokenize
from core.retrieval.page_fusion import page_fusion
from scripts.benchmark_cpu_retrieval import build_pages, chunk_pages, measure, read_lines
from scripts.sync_local_sources import PROCEDURES
from scripts.local_review_ui import resource_check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--encoder', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(ROOT):
        parser.error('Raw results must remain outside the repository')
    resource_check(args.out.parent)
    os.environ.update(HF_HUB_OFFLINE='1', CUDA_VISIBLE_DEVICES='')
    import numpy as np
    import torch
    torch.set_num_threads(4)
    from sentence_transformers import SentenceTransformer
    encoder = SentenceTransformer(str(args.encoder), device='cpu', local_files_only=True)
    manifest = json.loads((ROOT / 'docs/SOURCE_DOCUMENTS.json').read_text(encoding='utf8'))
    pages = build_pages(manifest)
    chunks = chunk_pages(pages, 160, 30)
    cases = [r for r in read_lines(ROOT / 'data/eval/eval_cases.jsonl')
             if r.get('evidence') and r['category'] != 'insufficient']
    scopes = {tuple(r['procedure_refs']) for r in cases}
    rankers = {}
    for scope in scopes:
        if not scope or any(p not in PROCEDURES.values() for p in scope):
            raise ValueError('Unknown procedure scope')
        rows = [r for r in chunks if PROCEDURES.get(r['document']) in scope]
        rankers[scope] = ExperimentalRanker(rows, encoder)
    results = []
    for case in cases:
        ranker = rankers[tuple(case['procedure_refs'])]
        query = case['question']
        gold = {(e['document'], e['page']) for e in case['evidence']}
        t = time.monotonic()
        baseline = ranker.rank(query, 'hybrid', 5)
        baseline_seconds = time.monotonic() - t
        t = time.monotonic()
        lex = ranker.bm25.get_scores(tokenize(query))
        q = encoder.encode([query], normalize_embeddings=True, show_progress_bar=False)[0]
        candidate = page_fusion(ranker.rows, lex, ranker.vectors @ q, 5)
        results.append({'id': case['id'], 'baseline': measure(baseline, gold),
                        'page_fusion': measure(candidate, gold), 'baseline_seconds': baseline_seconds,
                        'page_fusion_seconds': time.monotonic() - t})
    with args.out.open('x', encoding='utf8') as f:
        json.dump(results, f, indent=2)
    for name in ('baseline', 'page_fusion'):
        n = len(results)
        print(name, {'n': n, 'hit1': sum(r[name]['first_rank'] == 1 for r in results) / n,
                     'hit5': sum(r[name]['first_rank'] is not None for r in results) / n,
                     'mrr5': sum(1 / r[name]['first_rank'] if r[name]['first_rank'] else 0 for r in results) / n,
                     'seconds': sum(r[name + '_seconds'] for r in results) / n})


if __name__ == '__main__':
    main()
