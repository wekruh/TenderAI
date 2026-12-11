"""Detect shared normalized word shingles between real test and model data."""
import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_TRAINING = ('train.jsonl', 'train_v2.jsonl')
DEFAULT_VALIDATION = ('valid.jsonl',)


def normalize(text):
    """Lowercase and remove digits/punctuation while retaining Unicode letters."""
    text = ''.join(ch for ch in text.lower() if ch.isalpha() or ch.isspace())
    return ' '.join(text.split())


def shingles(text, size=8):
    words = normalize(text).split()
    return {tuple(words[i:i + size]) for i in range(max(0, len(words) - size + 1))}


def _read_rows(path):
    return [json.loads(line) for line in pathlib.Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def _user_text(row):
    for message in row.get('messages', []):
        if message.get('role') == 'user':
            return message.get('content', '')
    return ''


def find_leaks(real_rows, training_paths, size=8):
    """Return (real row, training row, shared shingle) for every matching pair."""
    indexed = []
    for path in training_paths:
        for row in _read_rows(path):
            text = _user_text(row)
            indexed.append((pathlib.Path(path).name, row, shingles(text, size)))
    leaks = []
    for real in real_rows:
        real_shingles = shingles(_user_text(real), size)
        for filename, train, train_shingles in indexed:
            shared = real_shingles & train_shingles
            if shared:
                leaks.append((real, filename, train, sorted(shared)[0]))
    return leaks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=pathlib.Path, default=ROOT / 'data/finetune')
    args = parser.parse_args(argv)
    from finetune.real_test import build
    real_rows = build()
    training_leaks = find_leaks(real_rows, [args.data_dir / name for name in DEFAULT_TRAINING])
    validation_leaks = find_leaks(real_rows, [args.data_dir / name for name in DEFAULT_VALIDATION])
    for real, filename, train, shared in training_leaks:
        print(f"LEAK real={real['metadata'].get('id')} training={filename} "
              f"id={train.get('metadata', {}).get('id', '?')} shingle={' '.join(shared)!r}")
    for real, filename, valid, shared in validation_leaks:
        print(f"WARN real={real['metadata'].get('id')} validation={filename} "
              f"id={valid.get('metadata', {}).get('id', '?')} shingle={' '.join(shared)!r}")
    print(f'leakage pairs: {len(training_leaks)}')
    return 1 if training_leaks else 0


if __name__ == '__main__':
    raise SystemExit(main())
