"""Test scoped QA comparison on real public comparison cases."""
import json
import os
import pathlib
import shutil
import sqlite3
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.generation.answer import document_names
from core.generation.scoped_qa import answer_comparison
from scripts.qa_eval_runtime import load_qa_model


def main():
    os.environ['HF_HUB_OFFLINE'] = '1'
    import torch
    torch.set_num_threads(2)
    import core.retrieval.search as retrieval
    cases = [json.loads(l) for l in (ROOT / 'data/eval/eval_cases.jsonl').read_text().splitlines()]
    cases = [c for c in cases if c['id'] in ('X01', 'X02')]
    model = load_qa_model(ROOT / 'models/colab-qa-adapter')
    if not model.has_adapter:
        raise RuntimeError('QA adapter not loaded')
    names = document_names()
    rows = []
    with tempfile.TemporaryDirectory(prefix='tenderai-comparison-') as directory:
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
            parts = answer_comparison(model, search, case['question'], case['procedure_refs'], names)
            rows.append({'id': case['id'], 'expected': case['expected_answer'],
                         'answer_points': case.get('answer_points', []), 'evidence': case['evidence'],
                         'parts': parts})
            print(case['id'], 'completed', flush=True)
            out = ROOT / 'results/local_grounding_check/colab_qa_comparisons.json'
            out.write_text(json.dumps({'scope': 'experimental scoped comparison, focused retrieval', 'rows': rows},
                                      ensure_ascii=False, indent=2) + '\n')
        search.db.close()
    out = ROOT / 'results/local_grounding_check/colab_qa_comparisons.json'
    out.write_text(json.dumps({'scope': 'experimental scoped comparison, focused retrieval', 'rows': rows},
                              ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
