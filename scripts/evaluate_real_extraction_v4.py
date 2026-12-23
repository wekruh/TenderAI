"""Evaluate a local V4 adapter on reviewed development excerpts.

Uses the V3 archive's prompt and greedy decoding. Requires a local pinned
snapshot and a local adapter. No data is uploaded.
"""
import argparse
import hashlib
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.metrics import aggregate, score_one
from scripts.compare_real_extraction import load_references

REVISION = '989aa7980e4cf806f80c7fef2b1adb7bc71aa306'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-path', type=pathlib.Path, required=True)
    parser.add_argument('--adapter', type=pathlib.Path, required=True)
    parser.add_argument('--data', type=pathlib.Path, default=ROOT / 'data/finetune/test_real.jsonl')
    parser.add_argument('--device', choices=['mps', 'cpu'], default='mps')
    parser.add_argument('--out', type=pathlib.Path, required=True, help='New output directory')
    args = parser.parse_args()
    if args.model_path.resolve().name != REVISION:
        parser.error('Expected the pinned local model snapshot')
    weights = args.adapter / 'adapter_model.safetensors'
    config = args.adapter / 'adapter_config.json'
    if not weights.is_file() or not config.is_file():
        parser.error('Adapter weights and configuration required')
    references = load_references(args.data)
    rows = [json.loads(line) for line in args.data.read_text(encoding='utf-8').splitlines() if line.strip()]
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel
    if args.device == 'mps' and not torch.backends.mps.is_available():
        parser.error('MPS is unavailable')
    args.out.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(4)
    torch.manual_seed(42)
    settings = {'evaluation_role': 'development_comparison', 'model_revision': REVISION,
                'device': args.device, 'dtype': 'float16' if args.device == 'mps' else 'float32',
                'max_new_tokens': 320, 'decoding': 'greedy', 'data_sha256': digest(args.data),
                'adapter_weights_sha256': digest(weights), 'adapter_config_sha256': digest(config),
                'torch': str(torch.__version__)}
    (args.out / 'settings.json').write_text(json.dumps(settings, indent=2), encoding='utf-8')
    tok = AutoTokenizer.from_pretrained(str(args.model_path), local_files_only=True)
    dtype = torch.float16 if args.device == 'mps' else torch.float32
    model = AutoModelForCausalLM.from_pretrained(str(args.model_path), torch_dtype=dtype,
                                                  local_files_only=True).to(args.device)
    model = PeftModel.from_pretrained(model, str(args.adapter), local_files_only=True)
    model.eval()
    scores = []
    with (args.out / 'predictions.jsonl').open('w', encoding='utf-8') as stream:
        for i, row in enumerate(rows):
            meta = row['metadata']
            ref = references[meta['id']]['reference']
            prompt = tok.apply_chat_template(row['messages'][:-1], tokenize=False, add_generation_prompt=True)
            enc = tok(prompt, return_tensors='pt', add_special_tokens=False).to(args.device)
            start = time.monotonic()
            with torch.inference_mode():
                generated = model.generate(**enc, max_new_tokens=320, do_sample=False, pad_token_id=tok.eos_token_id)
            raw = tok.decode(generated[0, enc['input_ids'].shape[1]:], skip_special_tokens=True)
            score = score_one(raw, ref)
            scores.append(score)
            result = {'index': i, **{k: meta[k] for k in ('id', 'procedure', 'document', 'page')},
                      'model': 'v4', 'reference': ref, 'raw_output': raw, 'score': score,
                      'seconds': round(time.monotonic() - start, 3)}
            stream.write(json.dumps(result, ensure_ascii=False) + '\n')
            stream.flush()
            print(i + 1, '/', len(rows), flush=True)
    (args.out / 'metrics.json').write_text(json.dumps(aggregate(scores), indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
