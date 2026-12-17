"""Integrity and stage checks for the V5 research-only training run."""
import hashlib
import json
import math
import shutil

SNAPSHOT_HASHES = {
    'LICENSE': 'ef52482bb785733093dc9a2e8edd8e764c77d12d8e9d8f10a80c9b547d32d0f9',
    'config.json': 'eed00b17e22553979d090fa492e587e92885e328914c8e0b0b78f0a0d3576b3b',
    'generation_config.json': 'ea35dfb6fc5051b01114f9b995820d55dab01ed33ee490f6378b442af82c09f9',
    'model.safetensors.index.json': 'bc8aaa0c87d4335177e01c765f1de0db81661c67c1a72fbfb0d521b09f5ddc56',
    'tokenizer.json': 'c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539',
    'tokenizer_config.json': '5b5d4f65d0acd3b2d56a35b56d374a36cbc1c8fa5cf3b3febbbfabf22f359583',
    'vocab.json': 'ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910',
    'merges.txt': '599bab54075088774b1733fde865d5bd747cbcc7a547c5bc12610e874e26f5e3',
    'model-00001-of-00002.safetensors': '67347b23fb4165b652eb6611f5e1f2a06dfcddba8e909df1b2b0b1857bee06c2',
    'model-00002-of-00002.safetensors': 'a40d941d0e7e0b966ad8b62bb6d6b7c88cce1299197b599d9d0a4ce59aabfc1d',
}
DATA_HASHES = {
    'train': ('78a55932683f184b39302ad9024afbb86f82312f597ad3aebf9627b5888a9100', 2010),
    'valid': ('768246ddc475a4dd456777df55610076db93aa41a974886db1e2ec099dfe5026', 46),
    'test_synthetic': ('8e35b7f95a64a64871a077231ce762349090335b5b43f17afbc9d99fbb20b1a2', 46),
}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verify_snapshot(path):
    """Verify the official pinned files, including both weight shards."""
    for name, expected in SNAPSHOT_HASHES.items():
        if not (path / name).is_file() or digest(path / name) != expected:
            raise ValueError(f'Pinned model file missing or changed: {name}')


def verify_data(files, raw):
    for split, (expected, count) in DATA_HASHES.items():
        # Git may check out the tracked LF corpus with CRLF on Windows.
        canonical = files[split].read_bytes().replace(b'\r\n', b'\n')
        if len(raw[split]) != count or hashlib.sha256(canonical).hexdigest() != expected:
            raise ValueError(f'{split}: expected unchanged V4 corpus ({count} rows)')


def verify_gate(out, stage, spec):
    """Require a completed matching prior run with finite losses and adapter."""
    if out is None:
        raise ValueError(f'Completed {stage} output required')
    try:
        info = json.loads((out / 'run_info.json').read_text())
        prior = info['spec']
        same = lambda s: {k: v for k, v in s.items() if k not in ('stage', 'epochs', 'limit')}
        if prior['stage'] != stage or same(prior) != same(spec):
            raise ValueError(f'{stage}: configuration mismatch')
        for key in ('train_loss', 'validation_loss', 'best_metric'):
            if not isinstance(info[key], (int, float)) or not math.isfinite(info[key]):
                raise ValueError(f'{stage}: non-finite {key}')
        adapter = out / 'adapter'
        if not (adapter / 'adapter_config.json').is_file() or not (adapter / 'adapter_model.safetensors').is_file():
            raise ValueError(f'{stage}: missing adapter')
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError(f'{stage}: incomplete prior run') from exc


def export_license(model_path, adapter):
    """Retain the research license and attribution with the derivative."""
    shutil.copyfile(model_path / 'LICENSE', adapter / 'LICENSE')
    (adapter / 'NOTICE').write_text(
        'Qwen is licensed under the Qwen RESEARCH LICENSE AGREEMENT, Copyright (c) Alibaba Cloud. '
        'All Rights Reserved.\n'
        'TenderAI modified this model through QLoRA fine-tuning. Improved using Qwen.\n',
        encoding='utf-8')
