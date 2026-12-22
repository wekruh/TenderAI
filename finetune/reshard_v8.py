"""Losslessly re-shard the pinned local model to bound Windows loader RAM."""
import argparse
import json
import math
import pathlib
import shutil

from .training_state_v5 import digest, verify_snapshot

SIZES = {'BF16': 2, 'F16': 2, 'F32': 4, 'F64': 8, 'I64': 8, 'I32': 4,
         'I16': 2, 'I8': 1, 'U8': 1, 'BOOL': 1}
SMALL_FILES = ('LICENSE', 'config.json', 'generation_config.json', 'tokenizer.json',
               'tokenizer_config.json', 'vocab.json', 'merges.txt')


def verify_derived(path):
    manifest = json.loads((path / 'reshard_manifest.json').read_text(encoding='utf-8'))
    for name, sha in manifest['files'].items():
        if pathlib.Path(name).name != name or digest(path / name) != sha:
            raise ValueError(f'Derived model file changed: {name}')
    return manifest


def main():
    from safetensors import safe_open
    from safetensors.torch import save_file
    import torch
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=pathlib.Path, required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.name != args.source.name:
        parser.error('A new directory named for the pinned revision is required')
    verify_snapshot(args.source)
    index = json.loads((args.source / 'model.safetensors.index.json').read_text(encoding='utf-8'))
    mapping = index['weight_map']
    groups, group, size, previous = [], [], 0, None
    for name, filename in sorted(mapping.items(), key=lambda pair: (pair[1], pair[0])):
        with safe_open(str(args.source / filename), framework='pt', device='cpu') as source:
            tensor = source.get_slice(name)
            nbytes = math.prod(tensor.get_shape()) * SIZES[tensor.get_dtype()]
        if group and (filename != previous or size + nbytes > 128 * 1024**2):
            groups.append(group)
            group, size = [], 0
        group.append((name, filename))
        size += nbytes
        previous = filename
    if group:
        groups.append(group)
    args.output.mkdir(parents=True)
    for name in SMALL_FILES:
        shutil.copyfile(args.source / name, args.output / name)
    new_map = {}
    for i, group in enumerate(groups, 1):
        filename = f'model-{i:05d}-of-{len(groups):05d}.safetensors'
        source_name = group[0][1]
        with safe_open(str(args.source / source_name), framework='pt', device='cpu') as source:
            tensors = {name: source.get_tensor(name) for name, _ in group}
            save_file(tensors, str(args.output / filename), metadata={'format': 'pt'})
            del tensors
        with safe_open(str(args.source / source_name), framework='pt', device='cpu') as source, \
             safe_open(str(args.output / filename), framework='pt', device='cpu') as dest:
            for name, _ in group:
                a, b = source.get_tensor(name), dest.get_tensor(name)
                if a.dtype != b.dtype or a.shape != b.shape or not torch.equal(a, b):
                    raise ValueError(f'Tensor verification failed: {name}')
                del a, b
                new_map[name] = filename
        print(f'Verified shard {i}/{len(groups)}', flush=True)
    (args.output / 'model.safetensors.index.json').write_text(
        json.dumps({'metadata': index['metadata'], 'weight_map': new_map}, indent=2), encoding='utf-8')
    hashes = {p.name: digest(p) for p in args.output.iterdir() if p.is_file()}
    (args.output / 'reshard_manifest.json').write_text(json.dumps({
        'source_revision': args.source.name, 'source_index_sha256': digest(args.source / 'model.safetensors.index.json'),
        'tensor_count': len(new_map), 'exact_tensor_comparison': True, 'files': hashes}, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
