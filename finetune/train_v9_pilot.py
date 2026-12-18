"""One bounded synthetic-only V9 QLoRA pilot. No full-training entry point."""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import time

os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'

from .data_v9 import pilot_tasks

MODEL_ID = 'Qwen/Qwen2.5-3B-Instruct'
MODEL_REVISION = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'

TRAIN_SHA = '78a55932683f184b39302ad9024afbb86f82312f597ad3aebf9627b5888a9100'
VALID_SHA = '768246ddc475a4dd456777df55610076db93aa41a974886db1e2ec099dfe5026'
PARENT_SHA = '544e70453d19f5a9b7de22be0f0b5fa1b9ce164994ef51c212ccf6bd71d70f5a'
RESHARD_SHA = 'da50cc92b33bb74eb5164b2674215e04c28fa0a0ca8df728190d54aa430c30fc'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_reshard(path):
    manifest = json.loads((path / 'reshard_manifest.json').read_text(encoding='utf8'))
    if manifest['source_revision'] != MODEL_REVISION or not manifest['exact_tensor_comparison']:
        raise ValueError('Unverified local reshard')
    for name, sha in manifest['files'].items():
        if Path(name).name != name or digest(path / name) != sha:
            raise ValueError('Derived model file mismatch')


def weight_change(parent, candidate):
    from safetensors import safe_open
    import torch
    changed, count, squared = 0, 0, 0.0
    with safe_open(str(parent), framework='pt', device='cpu') as old, safe_open(str(candidate), framework='pt', device='cpu') as new:
        if set(old.keys()) != set(new.keys()):
            raise ValueError('Adapter keys differ')
        for key in old.keys():
            a, b = old.get_tensor(key).float(), new.get_tensor(key).float()
            if a.shape != b.shape:
                raise ValueError('Adapter shape differs')
            delta = b - a
            if not torch.isfinite(delta).all():
                raise FloatingPointError('Nonfinite adapter delta')
            changed += torch.count_nonzero(delta).item()
            count += delta.numel()
            squared += delta.double().square().sum().item()
    if not changed:
        raise ValueError('Adapter weights did not change')
    return {'changed_elements': changed, 'total_elements': count, 'l2_delta': math.sqrt(squared)}


def prepare(data):
    if digest(data / 'train.jsonl') != TRAIN_SHA or digest(data / 'valid.jsonl') != VALID_SHA:
        raise ValueError('Frozen synthetic split hash mismatch')
    read = lambda path: [json.loads(s) for s in path.read_text(encoding='utf8').splitlines() if s.strip()]
    replay_pool, valid = read(data / 'train.jsonl'), read(data / 'valid.jsonl')
    if any(not r.get('metadata', {}).get('origin', '').startswith('synthetic')
           for r in replay_pool + valid):
        raise ValueError('Synthetic data required')
    tasks = pilot_tasks(8)
    replay = [replay_pool[i * (len(replay_pool) - 1) // (len(tasks) - 1)] for i in range(len(tasks))]
    train = [r for pair in zip(tasks, replay) for r in pair]
    user_text = lambda r: r['messages'][1]['content']
    if len({user_text(r) for r in train}) != len(train):
        raise ValueError('Duplicate pilot inputs')
    # Compare excerpt text, including the task prefix used in scoped prompts.
    def excerpt(r):
        return user_text(r).split('Excerpt:\n', 1)[-1].strip()
    if {excerpt(r) for r in train} & {excerpt(r) for r in valid}:
        raise ValueError('Training/validation excerpt overlap')
    return train, valid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('model', 'load-model', 'parent', 'data', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--precision', choices=('fp16', 'bf16'), default='fp16')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output must be a new directory')
    if args.model.resolve().name != MODEL_REVISION or args.load_model.resolve().name != MODEL_REVISION:
        parser.error('Pinned local model required')
    if digest(args.load_model / 'reshard_manifest.json') != RESHARD_SHA:
        parser.error('Reshard manifest mismatch')
    if digest(args.parent / 'adapter_model.safetensors') != PARENT_SHA:
        parser.error('Frozen V5 adapter required')
    if digest(args.parent / 'adapter_config.json') != '1162a87e8abbd04db6f2427d31c5aff5f09164f5ea55941be926c0b5fc4502b3':
        parser.error('Parent configuration mismatch')
    train, valid = prepare(args.data)
    spec = {'model': MODEL_ID, 'revision': MODEL_REVISION, 'epochs': 1, 'lr': 1e-5,
            'precision': args.precision,
            'seed': 42, 'batch_size': 1, 'gradient_accumulation': 1,
            'train_count': len(train), 'validation_count': len(valid),
            'tasks': dict(Counter(r['metadata'].get('task', 'replay') for r in train)),
            'parent_sha256': PARENT_SHA, 'train_sha256': TRAIN_SHA, 'valid_sha256': VALID_SHA,
            'sample_sha256': hashlib.sha256(json.dumps(train, sort_keys=True).encode()).hexdigest(),
            'code_sha256': {p: digest(Path(__file__).parent / p)
                            for p in ('train_v9_pilot.py', 'data_v9.py', 'multitask_prototype.py')}}
    if args.preflight:
        print(json.dumps(spec, indent=2))
        return
    from .training_state_v5 import verify_snapshot, export_license
    verify_snapshot(args.model)
    verify_reshard(args.load_model)
    import torch
    import psutil
    from peft import PeftModel, prepare_model_for_kbit_training
    from transformers import AutoTokenizer, TrainingArguments, set_seed
    from .train import Collator, FiniteCallback, FiniteTrainer, LogCallback, encode, load_model
    if not torch.cuda.is_available():
        parser.error('CUDA required')
    if args.precision == 'bf16' and not torch.cuda.is_bf16_supported():
        parser.error('BF16 is not supported by the local GPU')
    free, total = torch.cuda.mem_get_info()
    if total < 7.5 * 1024**3 or free < 6.5 * 1024**3 or psutil.virtual_memory().available < 2 * 1024**3:
        parser.error('Insufficient memory')
    set_seed(42)
    torch.set_num_threads(1)
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    def encode_all(rows):
        result = [encode(tok, row['messages'], 1536) for row in rows]
        if any(r is None or not any(x != -100 for x in r['labels']) for r in result):
            raise ValueError('Overlength or empty supervised sample')
        return result
    enc, val = encode_all(train), encode_all(valid)
    args.output.mkdir(parents=True)
    (args.output / 'training_spec.json').write_text(json.dumps(spec, indent=2), encoding='utf8')
    if args.precision == 'bf16':
        from transformers import AutoModelForCausalLM, BitsAndBytesConfig
        quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
                                   bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16)
        base = AutoModelForCausalLM.from_pretrained(str(args.load_model), local_files_only=True,
                    quantization_config=quant, device_map={'': 0})
    else:
        base = load_model(str(args.load_model), True)
    base.config.use_cache = False
    base = prepare_model_for_kbit_training(base, use_gradient_checkpointing=True)
    model = PeftModel.from_pretrained(base, str(args.parent), is_trainable=True, local_files_only=True)
    for p in model.parameters():
        if p.requires_grad:
            p.data = p.data.float()
    settings = TrainingArguments(output_dir=str(args.output / 'checkpoints'), num_train_epochs=1,
        learning_rate=1e-5, per_device_train_batch_size=1, per_device_eval_batch_size=1,
        gradient_accumulation_steps=1, lr_scheduler_type='cosine', warmup_steps=0,
        eval_strategy='epoch', save_strategy='no', logging_steps=5,
        fp16=args.precision == 'fp16', bf16=args.precision == 'bf16',
        gradient_checkpointing=True, seed=42, report_to='none', remove_unused_columns=False,
        logging_nan_inf_filter=False, dataloader_num_workers=0)
    log = LogCallback()
    # Record the source index if the existing finite-gradient guard stops a run.
    for i, row in enumerate(enc):
        row['_pilot_index'] = i
    class TracedCollator:
        def __call__(self, rows):
            indexes = [r.get('_pilot_index', -1) for r in rows]
            clean = [{k: v for k, v in r.items() if k != '_pilot_index'} for r in rows]
            batch = Collator(tok.pad_token_id)(clean)
            batch['_pilot_index'] = indexes
            return batch
    class TracedTrainer(FiniteTrainer):
        def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
            self.last_pilot_index = inputs.pop('_pilot_index')[0]
            return super().compute_loss(model, inputs, return_outputs=return_outputs,
                                        num_items_in_batch=num_items_in_batch)
    class TracedFiniteCallback(FiniteCallback):
        def on_pre_optimizer_step(self, args, state, control, model=None, **kwargs):
            try:
                return super().on_pre_optimizer_step(args, state, control, model=model, **kwargs)
            except FloatingPointError:
                index = getattr(trainer, 'last_pilot_index', None)
                print(json.dumps({'nonfinite_step': state.global_step, 'sample_index': index,
                    'sample_metadata': train[index]['metadata'] if index is not None and index >= 0 else None,
                    'precision': args.fp16 and 'fp16' or 'bf16'}), flush=True)
                raise
    trainer = TracedTrainer(model=model, args=settings, train_dataset=enc, eval_dataset=val,
        data_collator=TracedCollator(), callbacks=[log, TracedFiniteCallback()])
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic()
    result = trainer.train()
    final = trainer.evaluate()
    if (trainer.state.global_step < 1 or not trainer.state.epoch or trainer.state.epoch < .999
            or not math.isfinite(result.training_loss) or not math.isfinite(final['eval_loss'])):
        raise RuntimeError('Incomplete or nonfinite pilot')
    adapter = args.output / 'adapter'
    model.save_pretrained(str(adapter))
    tok.save_pretrained(str(adapter))
    export_license(args.model, adapter)
    change = weight_change(args.parent / 'adapter_model.safetensors', adapter / 'adapter_model.safetensors')
    info = {'spec': spec, 'train_loss': result.training_loss, 'validation_loss': final['eval_loss'],
            'optimizer_steps': trainer.state.global_step, 'weight_change': change,
            'runtime_seconds': round(time.monotonic() - start, 1),
            'peak_gpu_allocated_bytes': torch.cuda.max_memory_allocated()}
    (args.output / 'run_info.json').write_text(json.dumps(info, indent=2), encoding='utf8')
    (args.output / 'training_log.json').write_text(json.dumps(log.history, indent=2), encoding='utf8')
    print(json.dumps(info, indent=2), flush=True)


if __name__ == '__main__':
    main()
