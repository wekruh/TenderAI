"""Compare base and QA adapter on the same synthetic held out examples."""
import argparse
import json
import pathlib
import re
import time

import torch
from peft import PeftModel
from train import DEFAULT_MODEL, load_model
from transformers import AutoTokenizer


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
    p = argparse.ArgumentParser()
    p.add_argument('--adapter', default='qa_adapter')
    p.add_argument('--test', default='qa_data/test.jsonl')
    p.add_argument('--output', default='qa_results')
    p.add_argument('--limit', type=int, default=40)
    a = p.parse_args()
    if not torch.cuda.is_available():
        raise SystemExit('CUDA is required for this evaluation.')
    rows = [json.loads(s) for s in pathlib.Path(a.test).read_text().splitlines() if s][:a.limit]
    if not rows:
        raise SystemExit('No test examples.')
    tokenizer = AutoTokenizer.from_pretrained(a.adapter)
    model = PeftModel.from_pretrained(load_model(DEFAULT_MODEL, True), a.adapter).eval()
    out = pathlib.Path(a.output)
    out.mkdir(parents=True, exist_ok=True)
    predictions = []
    summary = {}
    for enabled in (False, True):
        label = 'adapter' if enabled else 'base'
        scores = []
        for row in rows:
            messages = row['messages']
            gold = json.loads(messages[-1]['content'])
            prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True)
            inputs = tokenizer(prompt, return_tensors='pt', add_special_tokens=False).to('cuda')
            from contextlib import nullcontext
            context = nullcontext() if enabled else model.disable_adapter()
            start = time.monotonic()
            with context, torch.inference_mode():
                ids = model.generate(**inputs, max_new_tokens=220, do_sample=False,
                                     pad_token_id=tokenizer.eos_token_id)
            raw = tokenizer.decode(ids[0, inputs['input_ids'].shape[1]:], skip_special_tokens=True)
            parsed = parse(raw)
            answer = str(parsed.get('answer', ''))
            expected = gold['answer']
            target = tokens(expected)
            overlap = len(tokens(answer) & target) / len(target) if target else 0
            gold_cites = {(c['document'], c['page']) for c in gold['citations']}
            cites = set()
            for c in parsed.get('citations', []) if isinstance(parsed.get('citations'), list) else []:
                if isinstance(c, dict) and isinstance(c.get('document'), str) and isinstance(c.get('page'), int):
                    cites.add((c['document'], c['page']))
            score = {'json_valid': bool(parsed and isinstance(parsed.get('answer'), str)
                                        and isinstance(parsed.get('citations'), list)),
                     'answer_token_recall': overlap, 'citations_exact': cites == gold_cites,
                     'answer_exact': answer.strip().casefold() == expected.strip().casefold()}
            scores.append(score)
            predictions.append({'model': label, 'procedure': row['metadata']['procedure'],
                                'expected': gold, 'raw': raw, 'scores': score,
                                'seconds': round(time.monotonic() - start, 2)})
        summary[label] = {k: sum(s[k] for s in scores) / len(scores) for k in scores[0]}
        summary[label]['n'] = len(scores)
    (out / 'predictions.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in predictions))
    (out / 'summary.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
