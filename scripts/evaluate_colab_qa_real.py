"""Compare QA adapter and base on real, reviewed source excerpts (oracle evidence)."""
import argparse
import json
import os
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.models.local_model import LocalModel
from finetune.qa_data import SYSTEM
import re


def parse(raw):
    start = raw.find('{')
    if start < 0:
        return {}
    try:
        value, _ = json.JSONDecoder().raw_decode(raw[start:])
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def tokens(text):
    return set(re.findall(r'\w+', str(text).casefold().replace(',', '')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', nargs='+', default=['D02', 'D05', 'D06', 'D10', 'X02', 'I01'])
    parser.add_argument('--adapter', default=str(ROOT / 'models/colab-qa-adapter'))
    parser.add_argument('--output', default=str(ROOT / 'results/local_grounding_check/colab_qa_real.json'))
    args = parser.parse_args()
    os.environ['HF_HUB_OFFLINE'] = '1'
    import torch
    torch.set_num_threads(4)
    cases = {r['id']: r for r in map(json.loads, (ROOT / 'data/eval/eval_cases.jsonl').read_text().splitlines())}
    model = LocalModel(adapter=args.adapter).load()
    if not model.has_adapter:
        raise RuntimeError('QA adapter was not loaded')
    rows = []
    out = pathlib.Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    for identifier in args.cases:
        case = cases[identifier]
        evidence = '\n\n'.join(f"[document {e['document']} page {e['page']}] {e['quote']}" for e in case['evidence'])
        messages = [{'role': 'system', 'content': SYSTEM},
                    {'role': 'user', 'content': f"Question: {case['question']}\n\nEvidence:\n{evidence or '(no evidence supplied)'}"}]
        for enabled in (False, True):
            start = time.monotonic()
            raw = model.chat(messages, adapter=enabled, max_new_tokens=220)
            parsed = parse(raw)
            expected = {(e['document'], e['page']) for e in case['evidence']}
            citations = {(c.get('document'), c.get('page')) for c in parsed.get('citations', [])
                         if isinstance(c, dict) and isinstance(c.get('document'), str) and isinstance(c.get('page'), int)}
            rows.append({'id': identifier, 'model': 'adapter' if enabled else 'base', 'raw': raw,
                         'expected': case['expected_answer'], 'answer_points': case.get('answer_points', []),
                         'json_valid': bool(parsed and isinstance(parsed.get('answer'), str) and isinstance(parsed.get('citations'), list)),
                         'citations_exact': citations == expected,
                         'answer_token_recall': len(tokens(parsed.get('answer', '')) & tokens(case['expected_answer'])) / max(1, len(tokens(case['expected_answer']))),
                         'seconds': round(time.monotonic() - start, 2)})
            out.write_text(json.dumps({'scope': 'real reviewed excerpts supplied directly; retrieval excluded', 'rows': rows}, ensure_ascii=False, indent=2) + '\n')
            print(identifier, rows[-1]['model'], rows[-1]['seconds'], flush=True)


if __name__ == '__main__':
    main()
