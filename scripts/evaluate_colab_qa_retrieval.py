"""Evaluate the Colab QA adapter with local retrieval and scoped comparisons."""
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

from core.generation.answer import check_citations, document_names, evidence_block, parse_answer
from scripts.qa_eval_runtime import load_qa_model
from finetune.qa_data import SYSTEM


def messages_for(question, hits, names, procedure=None):
    instruction = f'\nAnswer only for procedure {procedure}.' if procedure else ''
    return [{'role': 'system', 'content': SYSTEM},
            {'role': 'user', 'content': f'Question: {question}{instruction}\n\nEvidence:\n'
             + (evidence_block(hits, names) or '(no evidence supplied)')}]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', nargs='+')
    parser.add_argument('--output', default=str(ROOT / 'results/local_grounding_check/colab_qa_retrieval.json'))
    args = parser.parse_args()
    os.environ['HF_HUB_OFFLINE'] = '1'
    import torch
    torch.set_num_threads(4)
    import core.retrieval.search as retrieval
    cases = [json.loads(line) for line in (ROOT / 'data/eval/eval_cases.jsonl').read_text().splitlines()]
    cases = [c for c in cases if c['id'] in args.cases] if args.cases else [
        c for c in cases if c.get('evidence') and (c['id'].startswith('D') or c['id'].startswith('X'))]
    names = document_names()
    model = load_qa_model(ROOT / 'models/colab-qa-adapter')
    if not model.has_adapter:
        raise RuntimeError('QA adapter was not loaded')
    out = pathlib.Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = json.loads(out.read_text())['rows'] if out.exists() else []
    for row in rows:
        row.setdefault('device', 'cpu')
    with tempfile.TemporaryDirectory(prefix='tenderai-qa-retrieval-') as directory:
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

        def record(case, mode, raw, hits, elapsed):
            parsed = parse_answer(raw, 'advanced')
            ok, bad = check_citations(parsed['citations'], hits, names)
            gold = {(e['document'], e['page']) for e in case['evidence']}
            pages = {(names.get(h['document_id'], h['document_id']), int(h['page'])) for h in hits}
            rows.append({'id': case['id'], 'mode': mode, 'raw': raw, 'parsed': parsed,
                         'gold_pages': sorted(gold), 'retrieved_pages': sorted(pages),
                         'gold_all_retrieved': gold <= pages, 'valid_citations': ok,
                         'invalid_citations': bad, 'citation_set_exact': set(ok) == gold and not bad,
                         'expected': case['expected_answer'], 'answer_points': case.get('answer_points', []),
                         'seconds': round(elapsed, 2), 'device': model.device})
            out.write_text(json.dumps({'scope': 'local retrieval, focused, no reranker; exploratory',
                                       'rows': rows}, ensure_ascii=False, indent=2) + '\n')
            print(case['id'], mode, flush=True)

        for case in cases:
            if all(any(r['id'] == case['id'] and r['mode'] == mode for r in rows)
                   for mode in ('base', 'adapter')):
                continue
            pids = case.get('procedure_refs')
            hits = search.search(case['question'], procedure_ids=pids, hybrid=True, parent=True,
                                 rerank=False, focus=True)[:5]
            for enabled in (False, True):
                mode = 'adapter' if enabled else 'base'
                if any(r['id'] == case['id'] and r['mode'] == mode for r in rows):
                    continue
                start = time.monotonic()
                raw = model.chat(messages_for(case['question'], hits, names), adapter=enabled, max_new_tokens=220)
                record(case, 'adapter' if enabled else 'base', raw, hits, time.monotonic() - start)
        search.db.close()


if __name__ == '__main__':
    main()
