"""Independent CPU-only integrity and length audit for V6-A."""
import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.schema import validate_target
from finetune.synthetic_v6 import build, normalized


def read(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(corpus, tokenizer_path, old):
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(str(tokenizer_path), local_files_only=True)
    manifest = json.loads((corpus / 'manifest.json').read_text(encoding='utf-8'))
    provenance_errors = []
    if sha(ROOT / 'finetune/synthetic_v6.py') != manifest['generator_sha256']:
        provenance_errors.append('Generator hash mismatch')
    if sha(old / 'train.jsonl') != manifest['old_train_sha256']:
        provenance_errors.append('Legacy training hash mismatch')
    rebuilt = build(old)
    splits = {name: read(corpus / (name + '.jsonl')) for name in ('train', 'valid')}
    report = {'manifest_sha256': sha(corpus / 'manifest.json'), 'splits': {}, 'errors': provenance_errors}
    for name, rows in splits.items():
        path = corpus / (name + '.jsonl')
        if sha(path) != manifest['splits'][name]['sha256'] or len(rows) != manifest['splits'][name]['count']:
            report['errors'].append(name + ': manifest mismatch')
        if rows != rebuilt[name]:
            report['errors'].append(name + ': deterministic rebuild differs')
        lengths = []
        for start in range(0, len(rows), 32):
            batch = rows[start:start + 32]
            for row in batch:
                if validate_target(json.loads(row['messages'][-1]['content'])):
                    report['errors'].append(name + ': invalid target')
            texts = [tokenizer.apply_chat_template(r['messages'], tokenize=False) for r in batch]
            lengths.extend(map(len, tokenizer(texts, add_special_tokens=False)['input_ids']))
        report['splits'][name] = {
            'count': len(rows), 'sha256': sha(path), 'max_tokens': max(lengths),
            'over_1536': sum(n > 1536 for n in lengths),
            'origins': dict(Counter(r['metadata'].get('v6_origin') for r in rows)),
            'new_families': dict(Counter(r['metadata'].get('family') for r in rows
                                         if r['metadata'].get('v6_origin') == 'new_v6')),
        }
    texts = lambda rows: {normalized(r['messages'][1]['content']) for r in rows}
    new = lambda rows: [r for r in rows if r['metadata'].get('v6_origin') == 'new_v6']
    report['exact_normalized_overlap'] = {
        'train_valid': len(texts(splits['train']) & texts(splits['valid'])),
    }
    for name in ('valid', 'test_synthetic'):
        report['exact_normalized_overlap']['new_train_old_' + name] = len(texts(new(splits['train'])) & texts(read(old / (name + '.jsonl'))))
        report['exact_normalized_overlap']['new_valid_old_' + name] = len(texts(new(splits['valid'])) & texts(read(old / (name + '.jsonl'))))
    report['exact_normalized_overlap']['new_train_real_dev'] = len(texts(new(splits['train'])) & texts(read(ROOT / 'data/finetune/test_real.jsonl')))
    if any(report['exact_normalized_overlap'].values()):
        report['errors'].append('Exact normalized overlap')
    if any(s['over_1536'] for s in report['splits'].values()):
        report['errors'].append('Sequence exceeds training limit')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('corpus', 'tokenizer-path', 'old', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.corpus, args.tokenizer_path, args.old)
    with args.out.open('x', encoding='utf-8') as out:
        json.dump(report, out, indent=2)
    print(json.dumps(report, indent=2))
    return bool(report['errors'])


if __name__ == '__main__':
    raise SystemExit(main())
