"""V6-A synthetic-only CUDA QLoRA with pinned corpus and validation checkpoints."""
import argparse
import json
import math
import pathlib
import platform
import importlib.metadata as metadata
import time

import torch
import transformers
import peft
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoTokenizer, TrainingArguments, set_seed

from .training_state_v4 import validate_resume
from .training_state_v5 import verify_snapshot, verify_gate, export_license
from .training_state_v6 import verify_corpus, OLD_TRAIN_SHA256
from .train import (Collator, FiniteCallback, FiniteTrainer, LogCallback, check_splits,
                    encode, load_model, read_jsonl, sha256)

MODEL_ID = 'Qwen/Qwen2.5-3B-Instruct'
MODEL_REVISION = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'
TARGETS = ['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
def stage_rows(rows, limit):
    """Sample evenly across the ordered corpus for limited training stages."""
    if limit is None or limit >= len(rows):
        return rows
    if limit == 1:
        return rows[:1]
    return [rows[i * (len(rows) - 1) // (limit - 1)] for i in range(limit)]


STAGES = {'smoke': {'limit': 2, 'epochs': 1}, 'pilot': {'limit': 64, 'epochs': 1},
          'full': {'limit': None, 'epochs': 2}}




def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-path', required=True, help='Pinned local HF snapshot directory')
    parser.add_argument('--data', type=pathlib.Path, required=True)
    parser.add_argument('--manifest-sha256', required=True, help='Approved V6-A manifest SHA-256')
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--stage', choices=STAGES, required=True)
    parser.add_argument('--smoke-output', type=pathlib.Path)
    parser.add_argument('--pilot-output', type=pathlib.Path)
    parser.add_argument('--resume', help='Complete checkpoint directory in output/checkpoints')
    parser.add_argument('--profile', choices=('colab', 'low-vram'), default='colab')
    args = parser.parse_args()
    model_path = pathlib.Path(args.model_path).resolve()
    if model_path.name != MODEL_REVISION:
        parser.error('Model snapshot directory must match pinned revision')
    verify_snapshot(model_path)
    if not torch.cuda.is_available():
        parser.error('CUDA GPU required')
    if args.profile == 'colab':
        if torch.cuda.get_device_properties(0).total_memory < 10 * 1024**3:
            parser.error('At least 10 GiB GPU memory required for Colab profile')
    else:
        import psutil
        free, total = torch.cuda.mem_get_info()
        if total < 7.5 * 1024**3 or free < 6.5 * 1024**3:
            parser.error('Low-VRAM profile requires 7.5 GiB total and 6.5 GiB free GPU memory')
        if psutil.virtual_memory().available < 2 * 1024**3:
            parser.error('Low-VRAM profile requires 2 GiB available system RAM')
    set_seed(42)
    files = verify_corpus(args.data, args.manifest_sha256)
    raw = {s: read_jsonl(p) for s, p in files.items()}
    check_splits(raw)
    # V4 validation/test are historical holdouts. V4 training is intentionally
    # partly reused, but must not overlap the new V6 validation split.
    historical = pathlib.Path(__file__).resolve().parents[1] / 'data/finetune/v4'
    old_files = {s: historical / (s + '.jsonl') for s in ('train', 'valid', 'test_synthetic')}
    import hashlib
    if hashlib.sha256(old_files['train'].read_bytes().replace(b'\r\n', b'\n')).hexdigest() != OLD_TRAIN_SHA256:
        parser.error('Historical V4 training corpus hash mismatch')
    old = {s: read_jsonl(p) for s, p in old_files.items()}
    check_splits({'train': raw['train'], 'valid': raw['valid'],
                  'v4_valid': old['valid'], 'v4_test': old['test_synthetic']})
    check_splits({'train': old['train'], 'valid': raw['valid']})
    if any(not r.get('metadata', {}).get('origin', '').startswith('synthetic')
           for rows in raw.values() for r in rows):
        parser.error('Only synthetic data is permitted')
    stage = STAGES[args.stage]
    spec = {'model': MODEL_ID, 'revision': MODEL_REVISION, 'stage': args.stage, 'profile': args.profile,
            'corpus': 'V6-A synthetic only', 'manifest_sha256': args.manifest_sha256,
            'data_sha256': {s: sha256(p) for s, p in files.items()},
            'seed': 42, 'epochs': stage['epochs'], 'limit': stage['limit'],
            'sampling': 'evenly spaced for limited training stages', 'batch': 1, 'grad_accum': 8, 'max_len': 1536, 'lr': 1e-4,
            'lora_r': 16, 'lora_alpha': 32, 'lora_dropout': 0.05,
            'target_modules': TARGETS, 'scheduler': 'cosine',
            'code_sha256': {name: sha256(pathlib.Path(__file__).parent / name) for name in
                            ('train_v6.py', 'train.py', 'schema.py', 'training_state_v4.py',
                             'training_state_v5.py', 'training_state_v6.py')},
            'versions': {'torch': str(torch.__version__), 'transformers': transformers.__version__,
                         'peft': peft.__version__,
                         'bitsandbytes': metadata.version('bitsandbytes'),
                         'accelerate': metadata.version('accelerate')}}
    if args.stage == 'pilot':
        verify_gate(args.smoke_output, 'smoke', spec)
    elif args.stage == 'full':
        verify_gate(args.smoke_output, 'smoke', spec)
        verify_gate(args.pilot_output, 'pilot', spec)
    resume = validate_resume(args.output, spec, args.resume)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'training_spec.json').write_text(json.dumps(spec, indent=2))
    tokenizer = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    encoded, skipped = {}, {}
    for split in ('train', 'valid'):
        rows = (stage_rows(raw[split], stage['limit']) if split == 'train'
                else raw[split][:stage['limit']])
        entries = [encode(tokenizer, row['messages'], spec['max_len']) for row in rows]
        encoded[split] = [e for e in entries if e is not None]
        skipped[split] = len(entries) - len(encoded[split])
        if not encoded[split]:
            raise ValueError(f'{split}: no examples within token limit')
    model = load_model(str(model_path), True)
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05,
                          task_type='CAUSAL_LM', target_modules=TARGETS))
    for p in model.parameters():
        if p.requires_grad:
            p.data = p.data.float()
    model.print_trainable_parameters()
    steps = max(1, math.ceil(len(encoded['train']) / 8) * stage['epochs'])
    training_args = TrainingArguments(
        output_dir=str(args.output / 'checkpoints'), num_train_epochs=stage['epochs'],
        learning_rate=spec['lr'], per_device_train_batch_size=1, per_device_eval_batch_size=1,
        gradient_accumulation_steps=8, lr_scheduler_type='cosine', warmup_steps=max(1, int(steps * .05)),
        eval_strategy='steps', eval_steps=min(25, steps), save_strategy='steps',
        save_steps=min(25, steps), save_total_limit=3,
        load_best_model_at_end=True, metric_for_best_model='eval_loss', greater_is_better=False,
        logging_steps=5, fp16=True, gradient_checkpointing=True, seed=42, report_to='none',
        remove_unused_columns=False, logging_nan_inf_filter=False, dataloader_num_workers=0)
    log = LogCallback()
    trainer = FiniteTrainer(model=model, args=training_args, train_dataset=encoded['train'],
                            eval_dataset=encoded['valid'], data_collator=Collator(tokenizer.pad_token_id),
                            callbacks=[log, FiniteCallback()])
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic()
    result = trainer.train(resume_from_checkpoint=resume)
    final = trainer.evaluate()
    if not math.isfinite(result.training_loss) or not math.isfinite(final.get('eval_loss', float('nan'))):
        raise FloatingPointError('Non-finite loss; adapter not exported')
    if not trainer.state.best_model_checkpoint:
        raise RuntimeError('No validation-selected checkpoint')
    adapter = args.output / 'adapter'
    model.save_pretrained(str(adapter))
    tokenizer.save_pretrained(str(adapter))
    export_license(model_path, adapter)
    info = {'spec': spec, 'examples': {s: len(v) for s, v in encoded.items()},
            'skipped_too_long': skipped, 'train_loss': result.training_loss,
            'validation_loss': final['eval_loss'], 'best_checkpoint': trainer.state.best_model_checkpoint,
            'best_metric': trainer.state.best_metric, 'resumed_from': resume,
            'runtime_seconds': round(time.monotonic() - start, 1),
            'peak_gpu_memory_gb': round(torch.cuda.max_memory_allocated() / 1e9, 2),
            'gpu': torch.cuda.get_device_name(0), 'python': platform.python_version()}
    (args.output / 'run_info.json').write_text(json.dumps(info, indent=2))
    (args.output / 'training_log.json').write_text(json.dumps(log.history, indent=2))
    print(json.dumps(info, indent=2))


if __name__ == '__main__':
    main()
