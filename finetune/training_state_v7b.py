"""Build V7-B hard-plus-replay training data without consuming test examples."""
import hashlib
from pathlib import Path
from .train import read_jsonl, check_splits, sha256
from .training_state_v5 import verify_data

HARD_SHA256 = '0d20afa7879cbd01f77bd94f486104175e5a617af1e6c0cc7cea94adfe712f0a'


def replay_rows(rows, count=700):
    if len(rows) < count:
        raise ValueError('Insufficient replay rows')
    return [rows[i * (len(rows) - 1) // (count - 1)] for i in range(count)]


def build_rows(data, hard):
    files = {s: data / (s + '.jsonl') for s in ('train', 'valid', 'test_synthetic')}
    old = {s: read_jsonl(p) for s, p in files.items()}
    verify_data(files, old)
    if sha256(hard) != HARD_SHA256:
        raise ValueError('Hard corpus hash mismatch')
    new = read_jsonl(hard)
    if len(new) != 700 or any(r.get('metadata', {}).get('origin') != 'synthetic_v7_authored' for r in new):
        raise ValueError('Expected 700 authored synthetic rows')
    check_splits({'hard': new, 'train': old['train'], 'valid': old['valid'],
                  'test': old['test_synthetic']})
    rows = {'train': replay_rows(old['train']) + new, 'valid': old['valid']}
    return rows, {'hard': sha256(hard), **{s: sha256(p) for s, p in files.items()}}
