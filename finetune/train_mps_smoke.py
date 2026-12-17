"""Bounded, offline Apple MPS LoRA continuation experiment.

This is a smoke test on synthetic data, not a quality evaluation. It starts
from a supplied local PEFT adapter and saves a separate adapter in a new
output directory. No downloads or real tender labels are used.
"""
import argparse
import json
import os
import pathlib
import time

os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def select_rows(rows, families):
    """Select one new v3 example per family, independent of model outputs."""
    result = []
    for family in families:
        matches = [r for r in rows if r['metadata'].get('version') == 3
                   and r['metadata'].get('family') == family]
        if not matches:
            raise ValueError(f'No v3 examples for {family}')
        result.append(sorted(matches, key=lambda r: r['messages'][1]['content'])[0])
    return result


def train_step(model, batch, optimizer, torch):
    optimizer.zero_grad(set_to_none=True)
    loss = model(**batch).loss
    if not torch.isfinite(loss):
        raise RuntimeError('Non-finite loss; experiment stopped')
    loss.backward()
    torch.nn.utils.clip_grad_norm_(
        [p for p in model.parameters() if p.requires_grad], 1.0, error_if_nonfinite=True
    )
    optimizer.step()
    return float(loss.detach().cpu())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=pathlib.Path, required=True, help='Local model snapshot directory')
    parser.add_argument('--adapter', type=pathlib.Path, required=True)
    parser.add_argument('--data', type=pathlib.Path, default=pathlib.Path('data/finetune/v3'))
    parser.add_argument('--out', type=pathlib.Path, required=True, help='New output directory')
    parser.add_argument('--steps', type=int, choices=range(1, 5), default=1,
                        help='Bounded number of continuation steps')
    args = parser.parse_args()
    if not args.base.is_dir() or not (args.adapter / 'adapter_config.json').is_file():
        parser.error('Both base snapshot and PEFT adapter must already exist locally')
    if args.out.exists():
        parser.error('Output must not exist')
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
    from finetune.metrics import aggregate, score_one
    from finetune.train import encode, Collator

    if not torch.backends.mps.is_available():
        parser.error('Apple MPS is unavailable')
    torch.set_num_threads(2)
    set_seed(173)
    train = select_rows(read_rows(args.data / 'train.jsonl'),
                        ['turnover_choice', 'staff_choice', 'equivalent', 'vague_experience'])[:args.steps]
    test = select_rows(read_rows(args.data / 'test_synthetic.jsonl'),
                       ['turnover_choice', 'vague_experience'])
    tokenizer = AutoTokenizer.from_pretrained(str(args.base), local_files_only=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    encoded = [encode(tokenizer, r['messages'], 1024) for r in train]
    if not all(encoded):
        raise ValueError('A training example exceeded the token limit')
    args.out.mkdir(parents=True, exist_ok=False)
    base = AutoModelForCausalLM.from_pretrained(
        str(args.base), dtype=torch.float16, local_files_only=True
    ).to('mps')
    model = PeftModel.from_pretrained(base, str(args.adapter), is_trainable=True, local_files_only=True)
    model.config.use_cache = True

    def evaluate():
        model.eval()
        outputs, scores = [], []
        with torch.inference_mode():
            for row in test:
                prompt = tokenizer.apply_chat_template(row['messages'][:-1], tokenize=False,
                                                       add_generation_prompt=True)
                tokens = tokenizer(prompt, add_special_tokens=False, return_tensors='pt').to('mps')
                generated = model.generate(**tokens, max_new_tokens=140, do_sample=False,
                                           pad_token_id=tokenizer.pad_token_id)
                output = tokenizer.decode(generated[0, tokens['input_ids'].shape[1]:],
                                          skip_special_tokens=True)
                scores.append(score_one(output, json.loads(row['messages'][-1]['content'])))
                outputs.append(output)
        return {'metrics': aggregate(scores), 'outputs': outputs}

    start = time.monotonic()
    before = evaluate()
    (args.out / 'before.json').write_text(json.dumps(before, indent=2), encoding='utf-8')
    print('Baseline evaluation saved', flush=True)
    model.train()
    model.config.use_cache = False
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=1e-5)
    collator = Collator(tokenizer.pad_token_id)
    losses = []
    for sample in encoded:
        batch = {k: v.to('mps') for k, v in collator([sample]).items()}
        losses.append(train_step(model, batch, optimizer, torch))
        print('Training step', len(losses), 'loss', losses[-1], flush=True)
    model.config.use_cache = True
    after = evaluate()
    model.save_pretrained(str(args.out / 'adapter'))
    result = {'description': 'Bounded synthetic smoke test, two held-out synthetic examples',
              'seed': 173, 'learning_rate': 1e-5, 'losses': losses,
              'train_families': [r['metadata']['family'] for r in train],
              'test_families': [r['metadata']['family'] for r in test],
              'before': before, 'after': after, 'seconds': round(time.monotonic() - start, 1),
              'torch': torch.__version__, 'device': 'mps'}
    (args.out / 'results.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
