"""Run a small local grounded-answer rehearsal on public evaluation cases."""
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
CASE_IDS = ('D02', 'D05', 'D06', 'D08', 'I01')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--cases', nargs='+', default=CASE_IDS,
                        help='Public evaluation case IDs to run')
    parser.add_argument('--focus', action='store_true', help='Use experimental page-focused retrieval')
    parser.add_argument('--prompt', choices=('advanced', 'advanced_v2', 'advanced_v3'), default='advanced')
    parser.add_argument('--no-rerank', action='store_true')
    args = parser.parse_args()
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ.setdefault('OMP_NUM_THREADS', '4')
    import core.retrieval.search as retrieval
    from core.generation.answer import document_names, generate_answer
    from core.models.local_model import LocalModel

    cases = {r['id']: r for r in (json.loads(s) for s in
             (ROOT / 'data/eval/eval_cases.jsonl').read_text().splitlines())}
    unknown = set(args.cases) - cases.keys()
    if unknown:
        parser.error('Unknown case IDs: ' + ', '.join(sorted(unknown)))
    names = document_names()
    with tempfile.TemporaryDirectory(prefix='tenderai-e2e-') as directory:
        temp = pathlib.Path(directory)
        processed = temp / 'data/processed'
        processed.mkdir(parents=True)
        with sqlite3.connect((ROOT / 'data/processed/tenderai.sqlite').as_uri() + '?mode=ro', uri=True) as source:
            with sqlite3.connect(processed / 'tenderai.sqlite') as dest:
                source.backup(dest)
        shutil.copytree(ROOT / 'data/processed/chroma', processed / 'chroma')
        retrieval.ROOT = temp
        connect = retrieval.connect
        retrieval.connect = lambda: connect(processed / 'tenderai.sqlite')
        search = retrieval.Search()
        model = LocalModel(adapter=None).load()
        results = []
        for identifier in args.cases:
            case = cases[identifier]
            start = time.monotonic()
            hits = search.search(case['question'], procedure_ids=case.get('procedure_refs'),
                                 hybrid=True, parent=True, rerank=not args.no_rerank, focus=args.focus)
            gold = {(e['document'], e['page']) for e in case.get('evidence', [])}
            pages = [(names.get(h['document_id'], h['document_id']), h['page']) for h in hits]
            result = generate_answer(model, case['question'], hits[:5], args.prompt)
            row = {'id': identifier, 'gold_page_found': bool(gold.intersection(pages)) if gold else None,
                   'pages': pages, 'answer': result['answer'], 'unsupported': result['unsupported'],
                   'insufficient': result['insufficient'], 'json_valid': result['json_valid'],
                   'valid_citations': result['valid_citations'], 'expected': case['expected_answer'],
                   'seconds': round(time.monotonic() - start, 2)}
            results.append(row)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps({'cases': results, 'config': {
                'focus': args.focus, 'prompt': args.prompt, 'rerank': not args.no_rerank},
                'review': 'technical inspection only'},
                                              ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            print(identifier, 'completed', flush=True)


if __name__ == '__main__':
    main()
