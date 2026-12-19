"""Prepare a lossless small-shard Qwen3-4B snapshot for Windows loading."""
import argparse
import json
import math
from pathlib import Path
import shutil

from .model_v7_snapshot import verify_snapshot
from .training_state_v5 import digest

SIZES = {'BF16': 2, 'F16': 2, 'F32': 4, 'F64': 8, 'I64': 8, 'I32': 4,
         'I16': 2, 'I8': 1, 'U8': 1, 'BOOL': 1}
SMALL_FILES = ('LICENSE', 'config.json', 'generation_config.json', 'tokenizer.json',
               'tokenizer_config.json', 'vocab.json', 'merges.txt')


def verify_derived(path):
    manifest = json.loads((path / 'reshard_manifest.json').read_text(encoding='utf-8'))
    files = manifest['files']
    if not files or not set(SMALL_FILES + ('model.safetensors.index.json',)).issubset(files):
        raise ValueError('Incomplete derived manifest')
    index = json.loads((path / 'model.safetensors.index.json').read_text(encoding='utf-8'))
    shards = set(index['weight_map'].values())
    if not shards or not shards.issubset(files):
        raise ValueError('Incomplete derived shard manifest')
    for name, sha in files.items():
        if Path(name).name != name or digest(path / name) != sha:
            raise ValueError(f'Derived model file changed: {name}')
    return manifest


def prepare(source, output):
    if output.exists() or output.name != source.name:
        raise ValueError('Use a new output directory named for the pinned revision')
    from safetensors import safe_open
    from safetensors.torch import save_file
    import torch

    verify_snapshot(source)
    index = json.loads((source / 'model.safetensors.index.json').read_text(encoding='utf8'))
    groups, group, size, previous = [], [], 0, None
    for name, filename in sorted(index['weight_map'].items(), key=lambda pair: (pair[1], pair[0])):
        with safe_open(str(source / filename), framework='pt', device='cpu') as shard:
            tensor = shard.get_slice(name)
            nbytes = math.prod(tensor.get_shape()) * SIZES[tensor.get_dtype()]
        if group and (filename != previous or size + nbytes > 128 * 1024**2):
            groups.append(group)
            group, size = [], 0
        group.append((name, filename))
        size += nbytes
        previous = filename
    if group:
        groups.append(group)
    output.mkdir(parents=True)
    for name in SMALL_FILES:
        shutil.copyfile(source / name, output / name)
    mapping = {}
    for i, group in enumerate(groups, 1):
        filename = f'model-{i:05d}-of-{len(groups):05d}.safetensors'
        with safe_open(str(source / group[0][1]), framework='pt', device='cpu') as src:
            tensors = {name: src.get_tensor(name) for name, _ in group}
            save_file(tensors, str(output / filename), metadata={'format': 'pt'})
            del tensors
        with safe_open(str(source / group[0][1]), framework='pt', device='cpu') as src, \
             safe_open(str(output / filename), framework='pt', device='cpu') as dst:
            for name, _ in group:
                a, b = src.get_tensor(name), dst.get_tensor(name)
                if a.dtype != b.dtype or a.shape != b.shape or not torch.equal(a, b):
                    raise ValueError(f'Tensor mismatch: {name}')
                mapping[name] = filename
                del a, b
    (output / 'model.safetensors.index.json').write_text(
        json.dumps({'metadata': index['metadata'], 'weight_map': mapping}, indent=2), encoding='utf8')
    hashes = {p.name: digest(p) for p in output.iterdir() if p.is_file()}
    (output / 'reshard_manifest.json').write_text(json.dumps({
        'source_revision': source.name, 'source_index_sha256': digest(source / 'model.safetensors.index.json'),
        'tensor_count': len(mapping), 'exact_tensor_comparison': True, 'files': hashes,
    }, indent=2), encoding='utf8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.source, args.output)


if __name__ == '__main__':
    main()
