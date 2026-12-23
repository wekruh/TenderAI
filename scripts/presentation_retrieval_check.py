"""Check local page retrieval against the document-only evaluation cases."""
import argparse
import json
import os
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rerank', action='store_true')
    parser.add_argument('--data-dir', type=pathlib.Path, default=ROOT / 'data/processed')
    parser.add_argument('--output', type=pathlib.Path)
    args = parser.parse_args()
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ.setdefault('OMP_NUM_THREADS', '4')
    import core.retrieval.search as retrieval
    from core.generation.answer import document_names

    cases = [json.loads(line) for line in (ROOT / 'data/eval/eval_cases.jsonl').read_text().splitlines()]
    cases = [case for case in cases if case['id'].startswith('D') and case.get('evidence')]
    names = document_names()
    with tempfile.TemporaryDirectory(prefix='tenderai-retrieval-') as temp:
        temp = pathlib.Path(temp)
        processed = temp / 'data/processed'
        processed.mkdir(parents=True)
        with sqlite3.connect((args.data_dir.resolve() / 'tenderai.sqlite').as_uri() + '?mode=ro', uri=True) as source:
            with sqlite3.connect(processed / 'tenderai.sqlite') as dest:
                source.backup(dest)
        shutil.copytree(args.data_dir / 'chroma', processed / 'chroma')
        retrieval.ROOT = temp
        original_connect = retrieval.connect
        retrieval.connect = lambda: original_connect(processed / 'tenderai.sqlite')
        search = retrieval.Search()
        results = []
        for case in cases:
            gold = {(e['document'], e['page']) for e in case['evidence']}
            hits = search.search(case['question'], k=5, procedure_ids=case.get('procedure_refs') or None,
                                 hybrid=True, parent=True, rerank=args.rerank)
            pages = [(names.get(h['document_id'], h['document_id']), h['page']) for h in hits]
            if case.get('procedure_refs'):
                assert all(h.get('procedure_id') in case['procedure_refs'] for h in hits), case['id']
            ranks = [i for i, page in enumerate(pages, 1) if page in gold]
            found = set(pages) & gold
            results.append({'id': case['id'], 'first_gold_rank': min(ranks) if ranks else None,
                            'gold_pages_found': len(found), 'gold_pages': len(gold),
                            'returned': len(pages)})
            print(case['id'], results[-1], flush=True)
        summary = {'rerank': args.rerank, 'cases': results,
                   'hit_at_5': sum(r['first_gold_rank'] is not None for r in results) / len(results),
                   'mrr_at_5': sum(1 / r['first_gold_rank'] if r['first_gold_rank'] else 0 for r in results) / len(results)}
        print(json.dumps(summary, indent=2), flush=True)
        if args.output:
            args.output.write_text(json.dumps(summary, indent=2) + '\n')


if __name__ == '__main__':
    main()
