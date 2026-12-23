"""Run frozen two-shot adaptive F against the pinned local V5 adapter."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys
import time

os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.adaptive_fewshot import canonical_digest, digest_text, input_text
from finetune.metrics import aggregate, score_one
from scripts.run_v5_inference_experiment import IDENTIFY, messages_for, verified_spans, strict_json

SELECTION_SHA = '680468c7ea4bf6d049131e3203b6605468aaac47686437d190a937887c8f3475'
REVISION = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024**2), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def main():
    import psutil
    if os.name == 'nt':
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('model', 'adapter', 'selection', 'train', 'data', 'out'):
        p.add_argument('--' + name, required=True, type=Path)
    p.add_argument('--synthetic', action='store_true')
    a = p.parse_args()
    if a.model.name != REVISION or sha(a.selection) != SELECTION_SHA:
        p.error('Pinned model and selection required')
    manifest = a.model / 'reshard_manifest.json'
    if sha(manifest) != 'da50cc92b33bb74eb5164b2674215e04c28fa0a0ca8df728190d54aa430c30fc':
        p.error('Verified local re-shard required')
    for name, expected in json.loads(manifest.read_text(encoding='utf-8'))['files'].items():
        if Path(name).name != name or sha(a.model / name) != expected:
            p.error('Re-shard file mismatch')
    if sha(a.adapter / 'adapter_model.safetensors') != '544e70453d19f5a9b7de22be0f0b5fa1b9ce164994ef51c212ccf6bd71d70f5a':
        p.error('Frozen V5 adapter required')
    if sha(a.adapter / 'adapter_config.json') != '1162a87e8abbd04db6f2427d31c5aff5f09164f5ea55941be926c0b5fc4502b3':
        p.error('Frozen V5 adapter configuration required')
    selection = json.loads(a.selection.read_text(encoding='utf-8'))
    if canonical_digest(a.train) != selection['train_sha256']:
        p.error('Training corpus mismatch')
    train, rows = read(a.train), read(a.data)
    if canonical_digest(a.data) != ('8e35b7f95a64a64871a077231ce762349090335b5b43f17afbc9d99fbb20b1a2' if a.synthetic else 'ba259d5bd26d2b66ce013287c2e8783879a61d3b7689f3cb11983b804b869ca3'):
        p.error('Evaluation data mismatch')
    demos = {}
    for row in rows:
        key = digest_text(input_text(row))
        picks = selection['queries'][key]
        if len(picks) != 2 or len({x['index'] for x in picks}) != 2:
            p.error('Invalid demonstration count')
        for pick in picks:
            if digest_text(input_text(train[pick['index']])) != pick['input_sha256']:
                p.error('Demonstration mismatch')
        demos[key] = [train[x['index']] for x in picks]
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, LogitsProcessorList
    from finetune.constrained_v5 import SchemaConstraint
    if not torch.cuda.is_available():
        p.error('CUDA required')
    torch.set_num_threads(1)
    torch.manual_seed(42)
    a.out.mkdir(parents=True, exist_ok=False)
    settings = {'method': 'adaptive-F', 'revision': REVISION, 'selection_sha256': SELECTION_SHA,
                'train_sha256_canonical': canonical_digest(a.train), 'data_sha256': sha(a.data),
                'adapter_sha256': sha(a.adapter / 'adapter_model.safetensors'), 'k': 2,
                'quantization': 'NF4 double quantization fp16 compute', 'seed': 42,
                'decoding': 'greedy', 'identify_max_new_tokens': 160, 'max_new_tokens': 320}
    (a.out / 'settings.json').write_text(json.dumps(settings, indent=2), encoding='utf-8')
    tok = AutoTokenizer.from_pretrained(str(a.model), local_files_only=True)
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
                               bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(str(a.model), quantization_config=quant, device_map={'': 0}, local_files_only=True)
    model = PeftModel.from_pretrained(model, str(a.adapter), local_files_only=True).eval()
    constraint = SchemaConstraint(tok, vocab_size=model.config.vocab_size)
    torch.cuda.reset_peak_memory_stats()
    def generate(messages, budget, constrained=False):
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        enc = tok(prompt, return_tensors='pt', add_special_tokens=False).to('cuda')
        kwargs = {'logits_processor': LogitsProcessorList([constraint.logits_processor(enc['input_ids'].shape[-1])])} if constrained else {}
        with torch.inference_mode():
            out = model.generate(**enc, max_new_tokens=budget, do_sample=False, pad_token_id=tok.eos_token_id, **kwargs)
        torch.cuda.synchronize()
        return tok.decode(out[0, enc['input_ids'].shape[-1]:], skip_special_tokens=True)
    scores = []
    with (a.out / 'predictions.jsonl').open('w', encoding='utf-8') as f:
        for i, row in enumerate(rows):
            text = input_text(row)
            excerpt = text.removeprefix('Excerpt:\n')
            start = time.monotonic()
            identified = generate([{'role': 'system', 'content': IDENTIFY}, {'role': 'user', 'content': excerpt}], 160)
            spans = verified_spans(identified, excerpt)
            original = row['messages'][:-1]
            msgs = messages_for('F', original, spans=spans)
            msgs[1:1] = [dict(m) for demo in demos[digest_text(text)] for m in demo['messages'][1:]]
            raw = generate(msgs, 320, True)
            reference = json.loads(row['messages'][-1]['content'])
            score = score_one(raw, reference)
            scores.append(score)
            meta = row['metadata']
            ident = f'synthetic-{i:03}' if a.synthetic else meta['id']
            f.write(json.dumps({'id': ident, 'raw_output': raw, 'reference': reference, 'score': score,
                                'verified_spans': spans, 'seconds': round(time.monotonic()-start, 4),
                                'demo_indices': [x['index'] for x in selection['queries'][digest_text(text)]]}, ensure_ascii=False) + '\n')
            f.flush()
            print(ident, flush=True)
    (a.out / 'metrics.json').write_text(json.dumps(aggregate(scores), indent=2), encoding='utf-8')
    (a.out / 'memory.json').write_text(json.dumps({'peak_allocated_bytes': torch.cuda.max_memory_allocated(),
        'peak_reserved_bytes': torch.cuda.max_memory_reserved()}, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
