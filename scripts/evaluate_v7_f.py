"""Evaluate a local Qwen3 adapter with the frozen F inference design."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.metrics import aggregate, score_one
from finetune.schema import parse_output, validate_target
from scripts.compare_real_extraction import read_rows, load_references
from scripts.evaluate_real_extraction_v5 import digest
from scripts.run_v5_inference_experiment import IDENTIFY, messages_for, verified_spans, strict_json

REVISION = '1cfa9a7208912126459214e8b04321603b3df60c'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('model-path', 'adapter', 'data', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--synthetic', action='store_true')
    args = parser.parse_args()
    if args.model_path.resolve().name != REVISION:
        parser.error('Pinned Qwen3 snapshot required')
    config = json.loads((args.adapter / 'adapter_config.json').read_text(encoding='utf8'))
    base = config.get('base_model_name_or_path')
    if base != 'Qwen/Qwen3-4B' and (not base or Path(base).resolve() != args.model_path.resolve()):
        parser.error('Adapter base mismatch')
    if args.synthetic:
        rows = read_rows(args.data)
        if any(not r.get('metadata', {}).get('origin', '').startswith('synthetic') for r in rows):
            parser.error('Synthetic rows required')
        refs = {f'synthetic-{i:03}': json.loads(r['messages'][-1]['content']) for i, r in enumerate(rows)}
    else:
        rows = read_rows(args.data)
        refs = {k: v['reference'] for k, v in load_references(args.data).items()}
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, LogitsProcessorList
    from peft import PeftModel
    from finetune.constrained_v5 import SchemaConstraint

    if not torch.cuda.is_available():
        parser.error('CUDA required')
    args.out.mkdir(parents=True, exist_ok=False)
    torch.manual_seed(42)
    torch.set_num_threads(4)
    tok = AutoTokenizer.from_pretrained(args.model_path, local_files_only=True)
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
                               bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(args.model_path, local_files_only=True,
                                                quantization_config=quant, device_map={'': 0})
    model = PeftModel.from_pretrained(model, args.adapter, local_files_only=True).eval()
    constraint = SchemaConstraint(tok, vocab_size=model.config.vocab_size)
    settings = {'method': 'F', 'revision': REVISION, 'non_thinking': True, 'seed': 42,
                'adapter_sha256': digest(args.adapter / 'adapter_model.safetensors'),
                'data_sha256': digest(args.data), 'quantization': 'NF4 double fp16',
                'identify_tokens': 160, 'extract_tokens': 320}
    (args.out / 'settings.json').write_text(json.dumps(settings, indent=2), encoding='utf8')

    def generate(messages, budget, constrained=False):
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                         enable_thinking=False)
        enc = tok(prompt, return_tensors='pt', add_special_tokens=False).to('cuda')
        options = {}
        if constrained:
            options['logits_processor'] = LogitsProcessorList([
                constraint.logits_processor(enc['input_ids'].shape[-1])])
        with torch.inference_mode():
            output = model.generate(**enc, max_new_tokens=budget, do_sample=False,
                                    pad_token_id=tok.eos_token_id, **options)
        torch.cuda.synchronize()
        ids = output[0, enc['input_ids'].shape[-1]:]
        return tok.decode(ids, skip_special_tokens=True)

    scores = []
    torch.cuda.reset_peak_memory_stats()
    with (args.out / 'predictions.jsonl').open('x', encoding='utf8') as out:
        for i, row in enumerate(rows):
            ident = f'synthetic-{i:03}' if args.synthetic else row['metadata']['id']
            excerpt = row['messages'][1]['content'].removeprefix('Excerpt:\n')
            start = time.monotonic()
            identification = generate([{'role': 'system', 'content': IDENTIFY},
                                       {'role': 'user', 'content': excerpt}], 160)
            spans = verified_spans(identification, excerpt)
            prompt = messages_for('F', row['messages'][:-1], spans=spans)
            raw = generate(prompt, 320, True)
            score = score_one(raw, refs[ident])
            scores.append(score)
            record = {'id': ident, 'reference': refs[ident], 'raw_output': raw,
                      'score': score, 'identify_raw': identification, 'verified_spans': spans,
                      'strict_json': strict_json(raw), 'schema_errors': validate_target(parse_output(raw)),
                      'seconds': round(time.monotonic() - start, 4)}
            out.write(json.dumps(record, ensure_ascii=False) + '\n')
            out.flush()
            print(ident, flush=True)
    result = {'scores': aggregate(scores), 'peak_allocated_bytes': torch.cuda.max_memory_allocated(),
              'peak_reserved_bytes': torch.cuda.max_memory_reserved()}
    (args.out / 'metrics.json').write_text(json.dumps(result, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
