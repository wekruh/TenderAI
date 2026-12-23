"""Bounded Apple Silicon MLX 4-bit LoRA pilot. No full training or downloads."""
import argparse
import json
import math
import pathlib
import shutil
import time

from finetune.training_state_v5 import verify_snapshot, verify_data, export_license

MODEL_ID = 'Qwen/Qwen2.5-3B-Instruct'
REVISION = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'
TARGETS = ['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
KEYS = ['self_attn.' + k for k in TARGETS[:4]] + ['mlp.' + k for k in TARGETS[4:]]


def peft_key(name):
    """Translate an MLX Qwen layer LoRA parameter to a PEFT key."""
    parts = name.split('.')
    if len(parts) != 5 or parts[0] != 'model' or parts[1] != 'layers':
        raise ValueError(f'Unexpected MLX parameter: {name}')
    _, _, layer, section, projection = parts
    if not layer.isdigit() or section not in ('self_attn', 'mlp'):
        raise ValueError(f'Unexpected MLX layer: {name}')
    projection, sep, which = projection.partition(':')
    if not sep or which not in ('lora_a', 'lora_b') or section + '.' + projection not in KEYS:
        raise ValueError(f'Unexpected MLX projection: {name}')
    side = 'A' if which == 'lora_a' else 'B'
    return f'base_model.model.model.layers.{layer}.{section}.{projection}.lora_{side}.weight'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-path', type=pathlib.Path, required=True)
    parser.add_argument('--data', type=pathlib.Path, default=pathlib.Path('data/finetune/v4'))
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--steps', type=int, choices=range(1, 5), default=2)
    args = parser.parse_args()
    model_path = args.model_path.resolve()
    if model_path.name != REVISION or args.output.exists():
        parser.error('Pinned snapshot and new output directory required')
    if shutil.disk_usage(args.output.parent).free < 2 * 1024**3:
        parser.error('At least 2 GiB free disk required')
    verify_snapshot(model_path)
    files = {s: args.data / (s + '.jsonl') for s in ('train', 'valid', 'test_synthetic')}
    raw = {s: [json.loads(l) for l in p.read_text().splitlines() if l.strip()] for s, p in files.items()}
    verify_data(files, raw)
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten
    from mlx_lm.utils import load_model, load_tokenizer
    from mlx_lm.tuner.utils import linear_to_lora_layers

    if not mx.metal.is_available():
        parser.error('Metal GPU required')
    mx.random.seed(42)
    start = time.monotonic()
    print('Loading pinned snapshot', flush=True)
    model, _ = load_model(model_path, lazy=True)
    nn.quantize(model, group_size=64, bits=4)
    mx.eval(model.parameters())
    print('In-memory 4-bit quantization complete', flush=True)
    model.freeze()
    linear_to_lora_layers(model, len(model.layers),
                          {'rank': 16, 'scale': 2.0, 'dropout': 0.05, 'keys': KEYS})
    tokenizer = load_tokenizer(model_path)
    optimizer = optim.AdamW(learning_rate=1e-4)

    def encode(row):
        messages = row['messages']
        prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True)
        full = tokenizer.apply_chat_template(messages, tokenize=False)
        prefix = tokenizer.encode(prompt, add_special_tokens=False)
        tokens = tokenizer.encode(full, add_special_tokens=False)
        if tokens[:len(prefix)] != prefix or len(tokens) > 1536:
            raise ValueError('Invalid or oversized training example')
        return mx.array(tokens)[None], len(prefix)

    def loss_fn(m, tokens, prefix):
        logits = m(tokens[:, :-1])
        targets = tokens[:, 1:]
        losses = nn.losses.cross_entropy(logits, targets)
        return losses[:, prefix - 1:].mean()

    train = [encode(raw['train'][i * (len(raw['train']) - 1) // max(1, args.steps - 1)])
             for i in range(args.steps)]
    valid = encode(raw['valid'][0])
    model.eval()
    before = float(loss_fn(model, *valid).item())
    if not math.isfinite(before):
        raise FloatingPointError('Non-finite initial validation loss')
    model.train()
    loss_and_grad = nn.value_and_grad(model, loss_fn)
    losses = []
    for tokens, prefix in train:
        loss, grad = loss_and_grad(model, tokens, prefix)
        value = float(loss.item())
        if not math.isfinite(value) or not all(
            bool(mx.all(mx.isfinite(v)).item()) for _, v in tree_flatten(grad)
        ):
            raise FloatingPointError('Non-finite loss or gradient')
        optimizer.update(model, grad)
        mx.eval(model.trainable_parameters(), optimizer.state)
        losses.append(value)
        print('Pilot step', len(losses), 'loss', value, flush=True)
    model.eval()
    after = float(loss_fn(model, *valid).item())
    if not math.isfinite(after):
        raise FloatingPointError('Non-finite final validation loss')
    weights = {}
    for name, value in tree_flatten(model.trainable_parameters()):
        base, _, side = name.rpartition('.')
        key = peft_key(base + ':' + side)
        weights[key] = value.T.astype(mx.float32)
    if len(weights) != len(model.layers) * len(KEYS) * 2:
        raise ValueError('Unexpected number of LoRA tensors')
    args.output.mkdir(parents=True, exist_ok=False)
    adapter = args.output / 'adapter'
    adapter.mkdir()
    mx.save_safetensors(str(adapter / 'adapter_model.safetensors'), weights)
    config = {'base_model_name_or_path': MODEL_ID, 'revision': REVISION, 'peft_type': 'LORA',
              'task_type': 'CAUSAL_LM', 'inference_mode': True, 'r': 16, 'lora_alpha': 32,
              'lora_dropout': 0.05, 'target_modules': TARGETS, 'bias': 'none'}
    (adapter / 'adapter_config.json').write_text(json.dumps(config, indent=2))
    export_license(model_path, adapter)
    report = {'scope': 'bounded MLX affine 4-bit pilot only; no full training',
              'model': MODEL_ID, 'revision': REVISION, 'steps': args.steps, 'losses': losses,
              'validation_loss_before': before, 'validation_loss_after': after,
              'seconds': round(time.monotonic() - start, 1),
              'peak_gpu_gb': round(mx.get_peak_memory() / 1e9, 2),
              'mlx_version': mx.__version__, 'lora_rank': 16, 'lora_scale': 2.0,
              'learning_rate': 1e-4, 'seed': 42, 'max_len': 1536,
              'training_rows': [i * (len(raw['train']) - 1) // max(1, args.steps - 1)
                                for i in range(args.steps)], 'validation_row': 0}
    (args.output / 'pilot_report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
