"""Offline, gated V5 continuation with condition-scoped real positives and replay."""
import argparse
import json
import math
import os
import pathlib
import time

os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'

from .data_v8 import condition_rows, normalized_input
from .training_state_v5 import verify_snapshot, export_license, digest
from .train_v5 import MODEL_ID, MODEL_REVISION
from .reshard_v8 import verify_derived


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def spaced(rows, count):
    if count >= len(rows):
        return rows
    if count == 1:
        return rows[:1]
    return [rows[i * (len(rows) - 1) // (count - 1)] for i in range(count)]


def weight_change(parent, candidate):
    from safetensors import safe_open
    import torch
    changed, elements, squared = 0, 0, 0.0
    with safe_open(str(parent), framework='pt', device='cpu') as old, safe_open(str(candidate), framework='pt', device='cpu') as new:
        if set(old.keys()) != set(new.keys()):
            raise ValueError('Exported adapter keys differ from parent')
        for key in old.keys():
            a, b = old.get_tensor(key).float(), new.get_tensor(key).float()
            if a.shape != b.shape:
                raise ValueError('Exported adapter shape differs')
            delta = b - a
            if not torch.isfinite(delta).all():
                raise FloatingPointError('Nonfinite adapter delta')
            changed += torch.count_nonzero(delta).item()
            elements += delta.numel()
            squared += delta.double().square().sum().item()
    if not changed:
        raise ValueError('No adapter weight changed')
    return {'changed_elements': changed, 'total_elements': elements, 'l2_delta': math.sqrt(squared)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('model', 'load-model', 'parent', 'candidates', 'gate', 'reserved', 'synthetic', 'real-eval', 'output'):
        parser.add_argument('--' + name, type=pathlib.Path, required=True)
    parser.add_argument('--stage', choices=['pilot', 'full'], required=True)
    parser.add_argument('--pilot-info', type=pathlib.Path)
    parser.add_argument('--lr', type=float, default=1e-5)
    args = parser.parse_args()
    if not 1e-5 <= args.lr <= 2e-5:
        parser.error('Learning rate outside approved range')
    if args.model.resolve().name != MODEL_REVISION:
        parser.error('Expected pinned Qwen2.5-3B snapshot')
    if (args.load_model.resolve().name != MODEL_REVISION or
            digest(args.load_model / 'reshard_manifest.json') != 'da50cc92b33bb74eb5164b2674215e04c28fa0a0ca8df728190d54aa430c30fc'):
        parser.error('Expected verified lossless local re-shard')
    derived = verify_derived(args.load_model)
    if derived['source_revision'] != MODEL_REVISION or not derived['exact_tensor_comparison']:
        parser.error('Unverified derived model')
    if args.output.exists():
        parser.error('Output must be a new directory')
    config = json.loads((args.parent / 'adapter_config.json').read_text(encoding='utf-8'))
    declared = config.get('base_model_name_or_path')
    if declared != MODEL_ID and (not declared or pathlib.Path(declared).resolve() != args.model.resolve()):
        parser.error('Parent is not the pinned model family')
    if digest(args.parent / 'adapter_config.json') != '1162a87e8abbd04db6f2427d31c5aff5f09164f5ea55941be926c0b5fc4502b3':
        parser.error('Parent configuration mismatch')
    if digest(args.parent / 'adapter_model.safetensors') != '544e70453d19f5a9b7de22be0f0b5fa1b9ce164994ef51c212ccf6bd71d70f5a':
        parser.error('Parent is not the frozen V5 adapter')
    if digest(args.gate) != '0e4195f459f70305ae71128697baa674fcc0d767df553e236925fcf6dae78451':
        parser.error('Experiment gate hash mismatch')
    if digest(args.candidates) != '86daa78d3375f1547f918c36c8d726bccb39c8a5aa82e834a859b43d665519e5':
        parser.error('Gated candidate hash mismatch')
    gates = json.loads(args.gate.read_text(encoding='utf-8'))
    clearance = {r['id']: r for r in gates}
    if len(clearance) != len(gates):
        parser.error('Duplicate gate IDs')
    reserved = json.loads(args.reserved.read_text(encoding='utf-8'))
    forbidden = {r['procedure'].casefold() for r in reserved}
    forbidden.update(r['metadata']['procedure'].casefold() for r in read_lines(args.real_eval))
    real, rejected = condition_rows(read_lines(args.candidates), clearance, forbidden)
    if not real:
        parser.error('No independently cleared real positives')
    synth_train = read_lines(args.synthetic / 'train.jsonl')
    valid = read_lines(args.synthetic / 'valid.jsonl')
    if any(not r.get('metadata', {}).get('origin', '').startswith('synthetic') for r in synth_train + valid):
        parser.error('Replay and validation must be synthetic')
    if digest(args.synthetic / 'train.jsonl') != '78a55932683f184b39302ad9024afbb86f82312f597ad3aebf9627b5888a9100' or digest(args.synthetic / 'valid.jsonl') != '768246ddc475a4dd456777df55610076db93aa41a974886db1e2ec099dfe5026':
        parser.error('Synthetic corpus hash mismatch')
    if args.stage == 'pilot':
        real = spaced(real, min(2, len(real)))
    replay = spaced(synth_train, min(len(synth_train), 4 * len(real)))
    train = []
    for index, item in enumerate(real):
        train.append(item)
        train.extend(replay[index * 4:(index + 1) * 4])
    if len({normalized_input(r) for r in train}) != len(train):
        parser.error('Duplicate training inputs')
    spec = {'model': MODEL_ID, 'revision': MODEL_REVISION, 'stage': args.stage, 'epochs': 1,
            'lr': args.lr, 'seed': 42, 'gradient_accumulation': 1, 'warmup_steps': 0,
            'real_count': len(real), 'replay_count': len(replay),
            'validation_count': len(valid), 'real_rejected': rejected,
            'objective': 'requested-field positive extraction; other conditions outside task',
            'gate_sha256': digest(args.gate), 'candidates_sha256': digest(args.candidates),
            'reserved_sha256': digest(args.reserved), 'real_eval_sha256': digest(args.real_eval),
            'parent_sha256': digest(args.parent / 'adapter_model.safetensors'),
            'reshard_manifest_sha256': digest(args.load_model / 'reshard_manifest.json'),
            'synthetic_train_sha256': digest(args.synthetic / 'train.jsonl'),
            'synthetic_valid_sha256': digest(args.synthetic / 'valid.jsonl'),
            'code_sha256': {p: digest(pathlib.Path(__file__).parent / p) for p in ('train_v8.py', 'data_v8.py')}}
    if args.stage == 'full':
        if not args.pilot_info:
            parser.error('Completed pilot info required')
        pilot = json.loads(args.pilot_info.read_text(encoding='utf-8'))
        if (pilot.get('spec', {}).get('stage') != 'pilot' or not math.isfinite(pilot.get('train_loss', float('nan')))
                or not math.isfinite(pilot.get('validation_loss', float('nan')))
                or pilot.get('optimizer_steps', 0) < 1 or pilot.get('weight_change', {}).get('changed_elements', 0) < 1
                or any(pilot['spec'].get(k) != spec[k] for k in ('gate_sha256', 'candidates_sha256', 'parent_sha256', 'lr', 'code_sha256'))):
            parser.error('Pilot gate mismatch or nonfinite loss')
    verify_snapshot(args.model)

    import torch
    from peft import PeftModel, prepare_model_for_kbit_training
    from transformers import AutoTokenizer, TrainingArguments, set_seed
    from .train import Collator, FiniteCallback, FiniteTrainer, LogCallback, encode, load_model
    import psutil
    if not torch.cuda.is_available():
        parser.error('CUDA required')
    free, total = torch.cuda.mem_get_info()
    if total < 7.5 * 1024**3 or free < 6.5 * 1024**3 or psutil.virtual_memory().available < 2 * 1024**3:
        parser.error('Insufficient free GPU or system memory')
    set_seed(42)
    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    def encode_rows(rows):
        encoded = [encode(tokenizer, r['messages'], 1536) for r in rows]
        if any(r is None for r in encoded):
            raise ValueError('Overlength row would alter the frozen sample')
        return encoded
    train_encoded, valid_encoded = encode_rows(train), encode_rows(valid)
    args.output.mkdir(parents=True)
    (args.output / 'training_spec.json').write_text(json.dumps(spec, indent=2), encoding='utf-8')
    base = load_model(str(args.load_model), True)
    base.config.use_cache = False
    base = prepare_model_for_kbit_training(base, use_gradient_checkpointing=True)
    model = PeftModel.from_pretrained(base, str(args.parent), is_trainable=True, local_files_only=True)
    for p in model.parameters():
        if p.requires_grad:
            p.data = p.data.float()
    training_args = TrainingArguments(output_dir=str(args.output / 'checkpoints'), num_train_epochs=1,
        learning_rate=args.lr, per_device_train_batch_size=1, per_device_eval_batch_size=1,
        gradient_accumulation_steps=1, lr_scheduler_type='cosine', warmup_steps=0,
        eval_strategy='epoch', save_strategy='no', logging_steps=5, fp16=True,
        gradient_checkpointing=True, seed=42, report_to='none', remove_unused_columns=False,
        logging_nan_inf_filter=False, dataloader_num_workers=0)
    log = LogCallback()
    trainer = FiniteTrainer(model=model, args=training_args, train_dataset=train_encoded,
        eval_dataset=valid_encoded, data_collator=Collator(tokenizer.pad_token_id), callbacks=[log, FiniteCallback()])
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic()
    result = trainer.train()
    if trainer.state.epoch is None or trainer.state.epoch < 0.999:
        raise RuntimeError('Training did not complete the requested epoch')
    final = trainer.evaluate()
    if not math.isfinite(result.training_loss) or not math.isfinite(final.get('eval_loss', float('nan'))):
        raise FloatingPointError('Non-finite loss; no adapter exported')
    adapter = args.output / 'adapter'
    model.save_pretrained(str(adapter))
    tokenizer.save_pretrained(str(adapter))
    export_license(args.model, adapter)
    if trainer.state.global_step < 1:
        raise RuntimeError('No optimizer steps performed')
    change = weight_change(args.parent / 'adapter_model.safetensors', adapter / 'adapter_model.safetensors')
    info = {'spec': spec, 'train_loss': result.training_loss, 'validation_loss': final['eval_loss'],
            'optimizer_steps': trainer.state.global_step, 'weight_change': change,
            'runtime_seconds': round(time.monotonic() - start, 1),
            'peak_gpu_allocated_bytes': torch.cuda.max_memory_allocated(), 'gpu': torch.cuda.get_device_name(0)}
    (args.output / 'run_info.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    (args.output / 'training_log.json').write_text(json.dumps(log.history, indent=2), encoding='utf-8')
    print(json.dumps(info, indent=2), flush=True)


if __name__ == '__main__':
    main()
