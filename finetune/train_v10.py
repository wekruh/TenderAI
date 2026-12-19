"""Bounded, offline V10 QA pilot. The application defaults are never modified."""
import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import time

from .qa_v10_data import digest, prepare

ROOT = Path(__file__).resolve().parents[1]
REVISION = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'
MANIFEST_SHA = 'da50cc92b33bb74eb5164b2674215e04c28fa0a0ca8df728190d54aa430c30fc'
MAX_LENGTH = 1536


def verify_base(base):
    base = Path(base).resolve()
    manifest = base / 'reshard_manifest.json'
    if base.name != REVISION or not manifest.is_file() or digest(manifest) != MANIFEST_SHA:
        raise ValueError('Pinned sharded base manifest required')
    info = json.loads(manifest.read_text(encoding='utf8'))
    if info.get('source_revision') != REVISION or not info.get('exact_tensor_comparison'):
        raise ValueError('Unverified base')
    for name, expected in info['files'].items():
        if Path(name).name != name or digest(base / name) != expected:
            raise ValueError('Base file mismatch: ' + name)
    return base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', required=True, type=Path)
    parser.add_argument('--hashes', required=True, type=Path, help='Frozen hashes of train.jsonl, valid.jsonl and audit.json')
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--mode', required=True, choices=('smoke', 'pilot'))
    parser.add_argument('--check-only', action='store_true')
    parser.add_argument('--authorize-training', action='store_true')
    args = parser.parse_args()
    if not args.check_only and (not args.authorize_training or os.environ.get('TENDERAI_V10_MONITORED') != '1'):
        parser.error('Training requires explicit authorization and the monitored launcher')
    output = args.output.resolve()
    if output.exists() or output.is_relative_to(ROOT):
        parser.error('Output must be a new directory outside the repository')
    hashes = json.loads(args.hashes.read_text(encoding='utf8'))
    train, valid = prepare(args.data, hashes)
    if args.check_only:
        base = verify_base(args.base)
        from transformers import AutoTokenizer
        from .train import encode
        tok = AutoTokenizer.from_pretrained(str(base), local_files_only=True)
        encoded = [encode(tok, row['messages'], MAX_LENGTH) for row in train + valid]
        if any(row is None or not any(v != -100 for v in row['labels']) for row in encoded):
            raise ValueError('Overlength or empty completion; no rows were silently dropped')
        print(json.dumps({'train': len(train), 'valid': len(valid), 'hashes': hashes,
                          'max_tokens': max(len(row['input_ids']) for row in encoded),
                          'max_length': MAX_LENGTH, 'tokenization_passed': True}, indent=2))
        return
    if any(os.environ.get(k) != '1' for k in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE')):
        parser.error('Offline model loading required')
    base_path = verify_base(args.base)
    import psutil
    if psutil.virtual_memory().percent >= 85 or psutil.disk_usage(str(output.parent)).free <= 35 * 1024**3:
        parser.error('Insufficient RAM or disk headroom')
    import torch
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        parser.error('CUDA with BF16 required')
    free, total = torch.cuda.mem_get_info()
    if free < 6 * 1024**3 or total < 7.5 * 1024**3:
        parser.error('Insufficient GPU memory headroom')
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, TrainingArguments, set_seed
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from .train import encode, Collator, FiniteCallback, LogCallback
    from .qa_v10_loss import CompletionTrainer
    set_seed(42)
    torch.set_num_threads(1)
    tok = AutoTokenizer.from_pretrained(str(base_path), local_files_only=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    def tokenize(rows):
        encoded = [encode(tok, row['messages'], MAX_LENGTH) for row in rows]
        if any(row is None or not any(v != -100 for v in row['labels']) for row in encoded):
            raise ValueError('Overlength or empty completion; no rows were silently dropped')
        return encoded
    enc, val = tokenize(train), tokenize(valid)
    if args.mode == 'smoke':
        enc = sorted(enc, key=lambda row: len(row['input_ids']), reverse=True)[:8]
        val = sorted(val, key=lambda row: len(row['input_ids']), reverse=True)[:4]
    output.mkdir(parents=True)
    code_files = ['finetune/train_v10.py', 'finetune/qa_v10_data.py', 'finetune/qa_v10_inference.py',
                  'finetune/qa_v10_loss.py',
                  'finetune/train.py', 'core/generation/experimental_verify.py',
                  'core/generation/experimental_grounded.py', 'core/retrieval/focused.py',
                  'scripts/run_v10_pilot.py', 'scripts/monitor_gpu_job.py']
    spec = {'revision': REVISION, 'manifest_sha256': MANIFEST_SHA, 'data_hashes': hashes,
            'mode': args.mode, 'train_rows': len(enc), 'valid_rows': len(val),
            'smoke_selection': 'longest-first' if args.mode == 'smoke' else None,
            'max_train_tokens': max(len(row['input_ids']) for row in enc),
            'max_valid_tokens': max(len(row['input_ids']) for row in val),
            'max_length': MAX_LENGTH, 'batch_size': 1, 'gradient_accumulation': 4,
            'precision': 'bf16', 'lora_r': 8, 'lora_alpha': 16,
            'targets': ['q_proj', 'v_proj'], 'learning_rate': 1e-4, 'seed': 42,
            'code_sha256': {name: digest(ROOT / name) for name in code_files},
            'procedure_counts': dict(Counter(r['metadata']['procedure'] for r in train))}
    (output / 'spec.json').write_text(json.dumps(spec, indent=2), encoding='utf8')
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
                               bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16)
    base = AutoModelForCausalLM.from_pretrained(str(base_path), local_files_only=True,
                                               quantization_config=quant, device_map={'': 0})
    base.config.use_cache = False
    base = prepare_model_for_kbit_training(base, use_gradient_checkpointing=True)
    model = get_peft_model(base, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05,
        target_modules=['q_proj', 'v_proj'], bias='none', task_type='CAUSAL_LM'))
    for p in model.parameters():
        if p.requires_grad:
            p.data = p.data.float()
    settings = TrainingArguments(output_dir=str(output / 'checkpoints'),
        max_steps=2 if args.mode == 'smoke' else math.ceil(len(enc) / 4),
        per_device_train_batch_size=1, per_device_eval_batch_size=1,
        gradient_accumulation_steps=4, learning_rate=1e-4, lr_scheduler_type='linear',
        warmup_steps=0, eval_strategy='no', save_strategy='no', logging_steps=1,
        bf16=True, fp16=False, gradient_checkpointing=True, seed=42,
        report_to='none', remove_unused_columns=False, logging_nan_inf_filter=False,
        dataloader_num_workers=0, label_names=['labels'])
    log = LogCallback()
    trainer = CompletionTrainer(model=model, args=settings, train_dataset=enc, eval_dataset=val,
                            data_collator=Collator(tok.pad_token_id), callbacks=[log, FiniteCallback()])
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic()
    result = trainer.train()
    evaluation = trainer.evaluate()
    if not math.isfinite(result.training_loss) or not math.isfinite(evaluation['eval_loss']):
        raise FloatingPointError('Non-finite final loss')
    adapter = output / 'adapter'
    model.save_pretrained(str(adapter))
    tok.save_pretrained(str(adapter))
    from safetensors import safe_open
    nonzero_b = False
    with safe_open(str(adapter / 'adapter_model.safetensors'), framework='pt', device='cpu') as saved:
        for name in saved.keys():
            tensor = saved.get_tensor(name)
            if not torch.isfinite(tensor).all():
                raise FloatingPointError('Non-finite saved adapter')
            if 'lora_B' in name and torch.count_nonzero(tensor).item():
                nonzero_b = True
    if not nonzero_b:
        raise RuntimeError('Saved LoRA B weights did not change from zero initialization')
    info = {'steps': trainer.state.global_step, 'train_loss': result.training_loss,
            'eval_loss': evaluation['eval_loss'], 'seconds': round(time.monotonic() - start, 3),
            'peak_cuda_bytes': torch.cuda.max_memory_allocated(),
            'nonzero_lora_b': nonzero_b,
            'adapter_sha256': digest(adapter / 'adapter_model.safetensors')}
    (output / 'run_info.json').write_text(json.dumps(info, indent=2), encoding='utf8')
    (output / 'training_log.json').write_text(json.dumps(log.history, indent=2), encoding='utf8')
    print(json.dumps(info, indent=2), flush=True)


if __name__ == '__main__':
    main()
