"""Compare page-focused retrieval with the current pipeline on public cases."""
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
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--rerank', action='store_true', help='Also compare cross-encoder variants')
    parser.add_argument('--cases-file', type=pathlib.Path, default=ROOT / 'data/eval/eval_cases.jsonl')
    args = parser.parse_args()
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ.setdefault('OMP_NUM_THREADS', '4')
    import core.retrieval.search as retrieval
    from core.generation.answer import document_names

    names = document_names()
    cases = [json.loads(line) for line in args.cases_file.read_text().splitlines() if line.strip()]
    cases = [case for case in cases if case.get('evidence') and case['category'] != 'insufficient']
    processed = ROOT / 'data/processed'
    configs = [(False, False), (True, False)]
    if args.rerank:
        configs += [(False, True), (True, True)]
    with tempfile.TemporaryDirectory(prefix='tenderai-focus-') as directory:
        temp = pathlib.Path(directory)
        target = temp / 'data/processed'
        target.mkdir(parents=True)
        with sqlite3.connect((processed / 'tenderai.sqlite').as_uri() + '?mode=ro', uri=True) as source:
            with sqlite3.connect(target / 'tenderai.sqlite') as dest:
                source.backup(dest)
        shutil.copytree(processed / 'chroma', target / 'chroma')
        retrieval.ROOT = temp
        connect = retrieval.connect
        retrieval.connect = lambda: connect(target / 'tenderai.sqlite')
        search = retrieval.Search()
        results = {}
        for focus, rerank in configs:
            label = f'focus={focus},rerank={rerank}'
            rows = []
            for case in cases:
                gold = {(e['document'], e['page']) for e in case['evidence']}
                start = time.monotonic()
                hits = search.search(case['question'], k=5, hybrid=True, parent=True,
                                     rerank=rerank, focus=focus,
                                     procedure_ids=case.get('procedure_refs') or None)
                pages = [(names.get(h['document_id'], h['document_id']), int(h['page'])) for h in hits]
                assert all(not case.get('procedure_refs') or h.get('procedure_id') in case['procedure_refs'] for h in hits)
                ranks = [i for i, p in enumerate(pages, 1) if p in gold]
                rows.append({'id': case['id'], 'first_rank': min(ranks) if ranks else None,
                             'recall': len(set(pages) & gold) / len(gold),
                             'seconds': round(time.monotonic() - start, 3), 'pages': pages})
            results[label] = {'n': len(rows), 'hit@5': sum(r['first_rank'] is not None for r in rows) / len(rows),
                              'mrr@5': sum(1 / r['first_rank'] if r['first_rank'] else 0 for r in rows) / len(rows),
                              'recall@5': sum(r['recall'] for r in rows) / len(rows),
                              'seconds_per_query': sum(r['seconds'] for r in rows) / len(rows),
                              'cases': rows}
            print(label, {k: v for k, v in results[label].items() if k != 'cases'}, flush=True)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
