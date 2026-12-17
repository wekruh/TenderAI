"""Compare retrieval variants on public comparison cases for diagnosis."""
import json
import pathlib
import shutil
import sqlite3
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import torch
    torch.set_num_threads(2)
    import core.retrieval.search as retrieval
    from core.generation.answer import document_names
    from core.generation.scoped_qa import comparison_queries

    names = document_names()
    cases = [json.loads(l) for l in (ROOT / 'data/eval/eval_cases.jsonl').read_text().splitlines()]
    rows = []
    with tempfile.TemporaryDirectory(prefix='tenderai-retrieval-diagnostic-') as directory:
        temp = pathlib.Path(directory)
        processed = temp / 'data/processed'
        processed.mkdir(parents=True)
        with sqlite3.connect((ROOT / 'data/processed/tenderai.sqlite').as_uri() + '?mode=ro', uri=True) as src:
            with sqlite3.connect(processed / 'tenderai.sqlite') as dest:
                src.backup(dest)
        shutil.copytree(ROOT / 'data/processed/chroma', processed / 'chroma')
        retrieval.ROOT = temp
        connect = retrieval.connect
        retrieval.connect = lambda: connect(processed / 'tenderai.sqlite')
        search = retrieval.Search()
        for case in cases:
            if case['id'] not in ('X01', 'X02'):
                continue
            gold = {(e['document'], e['page']) for e in case['evidence']}
            for procedure, query in comparison_queries(case['question'], case['procedure_refs']):
                variants = [('original', case['question'], False),
                            ('split', query, False),
                            ('reranked', query, True)]
                for label, q, rerank in variants:
                    hits = search.search(q, procedure_ids=[procedure], k=10, hybrid=True,
                                         parent=True, rerank=rerank, focus=True)
                    pages = [(names.get(h['document_id'], h['document_id']), h['page']) for h in hits]
                    rows.append({'id': case['id'], 'procedure': procedure, 'variant': label,
                                 'pages': pages, 'gold_ranks': [i + 1 for i, p in enumerate(pages) if p in gold]})
            print(case['id'], 'retrieval checked', flush=True)
        search.db.close()
    (ROOT / 'results/local_grounding_check/colab_qa_retrieval_diagnostic.json').write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
