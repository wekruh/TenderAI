"""Run the base or fine-tuned model on held-out files and score the outputs.

Both runs must use the same base weights, quantisation, prompt and greedy decoding:
  python finetune/evaluate.py --tag base
  python finetune/evaluate.py --tag finetuned --adapter outputs/adapter
  python finetune/compare.py results/finetune

Writes <out>/<tag>/<split>_predictions.jsonl and <out>/<tag>/metrics.json.
"""
import argparse
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.metrics import aggregate, score_one
from finetune.schema import parse_output


def read_jsonl(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]


def load(model_id, adapter, four_bit):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    tok = AutoTokenizer.from_pretrained(model_id)
    tok.padding_side = 'left'
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    kwargs = {'device_map': {'': 0}} if torch.cuda.is_available() else {}
    if four_bit and torch.cuda.is_available():
        kwargs['quantization_config'] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
                                                           bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
    else:
        kwargs['torch_dtype'] = torch.float16 if torch.cuda.is_available() else torch.float32
    model = AutoModelForCausalLM.from_pretrained(model_id, **kwargs)
    if adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter)
    model.eval()
    return tok, model


def generate(tok, model, batch_msgs, max_new_tokens):
    import torch
    prompts = [tok.apply_chat_template(m, tokenize=False, add_generation_prompt=True) for m in batch_msgs]
    enc = tok(prompts, return_tensors='pt', padding=True, add_special_tokens=False).to(model.device)
    with torch.no_grad():
        out = model.generate(input_ids=enc['input_ids'], attention_mask=enc['attention_mask'], max_new_tokens=max_new_tokens, do_sample=False, temperature=None, top_p=None, top_k=None,
                             pad_token_id=tok.pad_token_id)
    return [tok.decode(o[enc['input_ids'].shape[1]:], skip_special_tokens=True) for o in out]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='Qwen/Qwen2.5-1.5B-Instruct')
    ap.add_argument('--adapter', default=None)
    ap.add_argument('--tag', required=True)
    ap.add_argument('--data', default='data/finetune')
    ap.add_argument('--splits', default='test_real,test_synthetic')
    ap.add_argument('--out', default='results/finetune')
    ap.add_argument('--batch', type=int, default=8)
    ap.add_argument('--max-new-tokens', type=int, default=320)
    ap.add_argument('--limit', type=int, default=None)
    ap.add_argument('--no-4bit', action='store_true')
    a = ap.parse_args()
    out = pathlib.Path(a.out) / a.tag; out.mkdir(parents=True, exist_ok=True)
    tok, model = load(a.model, a.adapter, not a.no_4bit)
    metrics = {'tag': a.tag, 'model': a.model, 'adapter': a.adapter, 'quantization': 'none' if a.no_4bit else '4-bit NF4',
               'decoding': 'greedy', 'max_new_tokens': a.max_new_tokens, 'splits': {}}
    for split in a.splits.split(','):
        rows = read_jsonl(pathlib.Path(a.data) / f'{split}.jsonl')[:a.limit]
        preds, scores, start = [], [], time.time()
        for i in range(0, len(rows), a.batch):
            chunk = rows[i:i + a.batch]
            texts = generate(tok, model, [r['messages'][:-1] for r in chunk], a.max_new_tokens)
            for r, text in zip(chunk, texts):
                ref = json.loads(r['messages'][-1]['content'])
                s = score_one(text, ref)
                scores.append(s)
                preds.append({'input': r['messages'][1]['content'], 'reference': ref, 'raw_output': text,
                              'parsed': parse_output(text), 'score': s, 'metadata': r.get('metadata', {})})
            print(f'{a.tag} {split}: {min(i + a.batch, len(rows))}/{len(rows)}', flush=True)
        elapsed = time.time() - start
        m = aggregate(scores)
        m['seconds_per_example'] = round(elapsed / max(len(rows), 1), 3)
        metrics['splits'][split] = m
        with open(out / f'{split}_predictions.jsonl', 'w', encoding='utf-8') as f:
            f.writelines(json.dumps(p, ensure_ascii=False) + '\n' for p in preds)
        print(split, json.dumps(m))
    (out / 'metrics.json').write_text(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    main()
