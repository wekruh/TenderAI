"""QLoRA supervised fine-tuning for requirement extraction (CUDA; tested target: Kaggle T4).

Loss is computed on the assistant JSON only (prompt tokens masked).

Example:
  python finetune/train.py --data data/finetune --output outputs/adapter --epochs 2

Writes the adapter, tokenizer, training_log.json (loss curve) and run_info.json
(model, data hashes/counts, hyperparameters, hardware, runtime, peak memory).
"""
import argparse
import hashlib
import json
import math
import pathlib
import platform
import time
import unicodedata

import torch
from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, Trainer, TrainerCallback,
                          TrainingArguments, set_seed)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

if __package__:
    from .schema import validate_target
else:
    from schema import validate_target

DEFAULT_MODEL = 'Qwen/Qwen2.5-1.5B-Instruct'


def read_jsonl(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def check_splits(splits):
    """Check input and procedure separation without using held-out targets."""
    seen_inputs, seen_procedures, seen_templates = {}, {}, {}
    for split, rows in splits.items():
        if not rows:
            raise ValueError(f'{split}: empty split')
        for row in rows:
            messages = row.get('messages', [])
            if len(messages) < 2 or messages[1].get('role') != 'user':
                raise ValueError(f'{split}: missing user message')
            text = unicodedata.normalize('NFKC', messages[1]['content']).casefold()
            text = ' '.join(text.split())
            if not text:
                raise ValueError(f'{split}: empty input')
            meta = row.get('metadata') or {}
            procedure = meta.get('procedure') or meta.get('procedure_id')
            if meta.get('origin') == 'real_document' and not procedure:
                raise ValueError(f'{split}: real document requires a procedure identifier')
            for key, index, label in ((text, seen_inputs, 'input'),
                                      (str(procedure).casefold() if procedure else None, seen_procedures, 'procedure'),
                                      (meta.get('template'), seen_templates, 'template')):
                if key is None:
                    continue
                if key in index and index[key] != split:
                    raise ValueError(f'{label} shared by {index[key]} and {split}')
                index[key] = split
            if split in ('train', 'valid'):
                if len(messages) != 3 or [m.get('role') for m in messages] != ['system', 'user', 'assistant']:
                    raise ValueError(f'{split}: expected system, user and assistant messages')
                errors = validate_target(json.loads(messages[-1]['content']))
                if errors:
                    raise ValueError(f'{split}: invalid target: {errors}')


def encode(tokenizer, msgs, max_len):
    prompt = tokenizer.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    full = tokenizer.apply_chat_template(msgs, tokenize=False)
    if not full.startswith(prompt):
        raise ValueError('chat template: prompt is not a prefix of the full conversation')
    p_ids = tokenizer(prompt, add_special_tokens=False)['input_ids']
    f_ids = tokenizer(full, add_special_tokens=False)['input_ids']
    if f_ids[:len(p_ids)] != p_ids:
        raise ValueError('chat template: prompt tokens are not a prefix of the full conversation')
    if len(f_ids) > max_len:
        return None
    labels = [-100] * len(p_ids) + f_ids[len(p_ids):]
    return {'input_ids': f_ids, 'labels': labels, 'attention_mask': [1] * len(f_ids)}


class Collator:
    def __init__(self, pad_id):
        self.pad_id = pad_id

    def __call__(self, batch):
        n = max(len(b['input_ids']) for b in batch)
        pad = lambda seq, v: seq + [v] * (n - len(seq))
        return {
            'input_ids': torch.tensor([pad(b['input_ids'], self.pad_id) for b in batch]),
            'labels': torch.tensor([pad(b['labels'], -100) for b in batch]),
            'attention_mask': torch.tensor([pad(b['attention_mask'], 0) for b in batch]),
        }


class LogCallback(TrainerCallback):
    def __init__(self):
        self.history = []

    def on_log(self, args, state, control, logs=None, **kw):
        if logs:
            self.history.append({'step': state.global_step, 'epoch': state.epoch, **logs})


def check_gradients(model):
    """Stop before an optimizer update if any trainable gradient is non-finite."""
    finite = [torch.isfinite(p.grad).all() for p in model.parameters()
              if p.requires_grad and p.grad is not None]
    if finite and not torch.stack(finite).all().item():
        raise FloatingPointError('Non-finite trainable gradient; optimizer step stopped')


class FiniteCallback(TrainerCallback):
    def on_pre_optimizer_step(self, args, state, control, model=None, **kwargs):
        if model is not None:
            check_gradients(model)


class FiniteTrainer(Trainer):
    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        result = super().compute_loss(model, inputs, return_outputs=return_outputs,
                                      num_items_in_batch=num_items_in_batch)
        loss = result[0] if return_outputs else result
        if not torch.isfinite(loss.detach()).all().item():
            raise FloatingPointError('Non-finite loss; training stopped')
        return result


def load_model(model_id, four_bit, cpu=False):
    if cpu:
        return AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch.float32)
    kwargs = {'device_map': {'': 0}}
    if four_bit:
        kwargs['quantization_config'] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
                                                           bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
    else:
        kwargs['torch_dtype'] = torch.float16
    return AutoModelForCausalLM.from_pretrained(model_id, **kwargs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=DEFAULT_MODEL)
    ap.add_argument('--data', default='data/finetune')
    ap.add_argument('--output', default='outputs/adapter')
    ap.add_argument('--train-file', default='train.jsonl', help='file in --data used for training (e.g. train_v2.jsonl)')
    ap.add_argument('--epochs', type=float, default=2)
    ap.add_argument('--lr', type=float, default=2e-4)
    ap.add_argument('--batch', type=int, default=4)
    ap.add_argument('--grad-accum', type=int, default=4)
    ap.add_argument('--max-len', type=int, default=1024)
    ap.add_argument('--r', type=int, default=16)
    ap.add_argument('--alpha', type=int, default=32)
    ap.add_argument('--dropout', type=float, default=0.05)
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--no-4bit', action='store_true', help='plain LoRA on an fp16 base instead of QLoRA')
    ap.add_argument('--cpu-smoke', action='store_true', help='pipeline test only: CPU, fp32, plain LoRA (tiny models)')
    ap.add_argument('--limit', type=int, default=None, help='use only the first N examples per split')
    ap.add_argument('--heldout-file', action='append', default=[],
                    help='Additional held-out JSONL to check for overlap, relative to --data or absolute')
    a = ap.parse_args()
    if a.limit is not None and a.limit < 1:
        ap.error('--limit must be positive')
    if min(a.batch, a.grad_accum, a.max_len) < 1 or a.epochs <= 0:
        ap.error('batch, accumulation, length and epochs must be positive')
    if a.cpu_smoke:
        a.no_4bit = True
    elif not torch.cuda.is_available():
        raise SystemExit('CUDA GPU not available. On Kaggle: Settings -> Accelerator -> GPU T4 x2, Internet on.')
    set_seed(a.seed)
    out = pathlib.Path(a.output)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        ap.error('output must be a new or empty directory')
    data = pathlib.Path(a.data)
    files = {'train': data / a.train_file, 'valid': data / 'valid.jsonl'}
    raw = {split: read_jsonl(path) for split, path in files.items()}
    heldout_paths = [data / p for p in a.heldout_file]
    for name in ('test_synthetic.jsonl', 'test_real.jsonl'):
        path = data / name
        if path.exists() and path not in heldout_paths:
            heldout_paths.append(path)
    for i, path in enumerate(heldout_paths):
        if path.resolve() in {p.resolve() for p in files.values()}:
            ap.error('held-out file must differ from training and validation files')
        raw[f'heldout_{i}'] = read_jsonl(path)
    check_splits(raw)

    tokenizer = AutoTokenizer.from_pretrained(a.model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    splits, skipped = {}, {}
    for split in ('train', 'valid'):
        rows = raw[split][:a.limit]
        enc = [encode(tokenizer, r['messages'], a.max_len) for r in rows]
        splits[split] = [e for e in enc if e]
        skipped[split] = len(enc) - len(splits[split])
        if not splits[split]:
            raise ValueError(f'{split}: no examples within token limit')
    lengths = [len(e['input_ids']) for e in splits['train']]
    print(f"train {len(splits['train'])} valid {len(splits['valid'])} skipped {skipped} max_tokens {max(lengths)}")

    out.mkdir(parents=True, exist_ok=True)
    model = load_model(a.model, not a.no_4bit, a.cpu_smoke)
    model.config.use_cache = False
    if not a.no_4bit:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    elif not a.cpu_smoke:
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    lora = LoraConfig(r=a.r, lora_alpha=a.alpha, lora_dropout=a.dropout, task_type='CAUSAL_LM',
                      target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj'])
    model = get_peft_model(model, lora)
    for p in model.parameters():  # fp16 AMP needs fp32 trainable weights
        if p.requires_grad:
            p.data = p.data.float()
    model.print_trainable_parameters()

    log = LogCallback()
    total_steps = math.ceil(len(splits['train']) / (a.batch * a.grad_accum)) * math.ceil(a.epochs)
    warmup_steps = max(1, int(0.05 * total_steps))  # warmup_ratio was removed in transformers 5
    args = TrainingArguments(
        output_dir=str(out / 'checkpoints'), num_train_epochs=a.epochs, learning_rate=a.lr,
        per_device_train_batch_size=a.batch, per_device_eval_batch_size=a.batch, gradient_accumulation_steps=a.grad_accum,
        lr_scheduler_type='cosine', warmup_steps=warmup_steps, weight_decay=0.0, logging_steps=5,
        eval_strategy='steps', eval_steps=20, save_strategy='no', fp16=not a.cpu_smoke, use_cpu=a.cpu_smoke, report_to='none', seed=a.seed,
        gradient_checkpointing=not a.cpu_smoke, remove_unused_columns=False, dataloader_num_workers=0,
        logging_nan_inf_filter=False)
    trainer = FiniteTrainer(model=model, args=args, train_dataset=splits['train'], eval_dataset=splits['valid'],
                            data_collator=Collator(tokenizer.pad_token_id), callbacks=[log, FiniteCallback()])
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    start = time.time()
    result = trainer.train()
    runtime = time.time() - start
    final_eval = trainer.evaluate()
    if not math.isfinite(result.training_loss) or not math.isfinite(final_eval.get('eval_loss', float('nan'))):
        raise FloatingPointError('Non-finite final training or validation loss; adapter not saved')
    model.save_pretrained(str(out))
    tokenizer.save_pretrained(str(out))

    import transformers, peft
    info = {
        'base_model': a.model, 'method': 'LoRA' if a.no_4bit else 'QLoRA (4-bit NF4, double quant, fp16 compute)',
        'lora': {'r': a.r, 'alpha': a.alpha, 'dropout': a.dropout, 'target_modules': lora.target_modules and sorted(lora.target_modules)},
        'hyperparameters': {k: getattr(a, k) for k in ('epochs', 'lr', 'batch', 'grad_accum', 'max_len', 'seed')},
        'effective_batch': a.batch * a.grad_accum, 'scheduler': 'cosine, warmup 5%',
        'data': {s: {'file': str(files[s]), 'sha256': sha256(files[s]), 'examples': len(splits[s]), 'skipped_too_long': skipped[s]} for s in splits},
        'heldout_overlap_checks': [{'file': str(p), 'sha256': sha256(p), 'examples': len(raw[f'heldout_{i}'])}
                                   for i, p in enumerate(heldout_paths)],
        'max_train_tokens': max(lengths), 'train_loss': result.training_loss, 'final_eval_loss': final_eval.get('eval_loss'),
        'runtime_seconds': round(runtime, 1), 'peak_gpu_memory_gb': round(torch.cuda.max_memory_allocated() / 1e9, 2) if torch.cuda.is_available() else None,
        'gpu': torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu (smoke test)', 'python': platform.python_version(), 'torch': torch.__version__,
        'transformers': transformers.__version__, 'peft': peft.__version__,
    }
    (out / 'run_info.json').write_text(json.dumps(info, indent=2))
    (out / 'training_log.json').write_text(json.dumps(log.history, indent=2))
    print(json.dumps(info, indent=2))


if __name__ == '__main__':
    main()
