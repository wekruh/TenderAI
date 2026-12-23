"""Validate the approved V6-A synthetic corpus before training."""
import collections
import hashlib
import json
from pathlib import Path

from .training_state_v5 import DATA_HASHES, digest

OLD_TRAIN_SHA256 = DATA_HASHES['train'][0]
MANIFEST_OLD_TRAIN_SHA256 = 'cde64158f5c1a80ae62b62273dbd18e780a4f8a9f7181c9f26a6f364155d90fc'
V6A_MANIFEST_SHA256 = '14cf688b71d399c0e881ea1b785767a95e6f5885f4cdb5e2b744bede8c7dd11d'


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def verify_corpus(directory, manifest_sha256):
    manifest_path = directory / 'manifest.json'
    if manifest_sha256.lower() != V6A_MANIFEST_SHA256 or digest(manifest_path) != V6A_MANIFEST_SHA256:
        raise ValueError('V6 manifest does not match approved SHA-256')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if (manifest.get('version'), manifest.get('experiment'), manifest.get('old_train_sha256')) != (
            6, 'V6-A', MANIFEST_OLD_TRAIN_SHA256):
        raise ValueError('Expected V6-A manifest and pinned V4 training lineage')
    if manifest.get('origins') != {'legacy_v4_train': 1250, 'new_v6': 1350}:
        raise ValueError('Unexpected V6-A origin counts')
    files = {split: directory / f'{split}.jsonl' for split in ('train', 'valid')}
    for split, count in (('train', 2500), ('valid', 100)):
        spec = manifest['splits'][split]
        if spec['count'] != count or digest(files[split]) != spec['sha256']:
            raise ValueError(f'{split}: manifest count or hash mismatch')
        rows = read_rows(files[split])
        origins = collections.Counter(r.get('metadata', {}).get('v6_origin') for r in rows)
        expected = {'legacy_v4_train': 1250, 'new_v6': 1250} if split == 'train' else {'new_v6': 100}
        if len(rows) != count or origins != expected:
            raise ValueError(f'{split}: unexpected row or origin count')
        for row in rows:
            meta = row.get('metadata', {})
            if not str(meta.get('origin', '')).startswith('synthetic'):
                raise ValueError('Real or unknown origin is prohibited')
            if meta.get('v6_origin') == 'new_v6' and (
                    meta.get('origin') != 'synthetic_v6_authored' or not meta.get('procedure')):
                raise ValueError('New examples require synthetic origin and procedure')
    return files
