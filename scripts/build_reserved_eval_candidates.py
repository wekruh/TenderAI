"""Build quarantined, source-linked evaluation proposals locally. Never runs a model."""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCREEN_FILES = (
    'data/finetune/test_real.jsonl', 'data/finetune/train.jsonl',
    'data/finetune/train_v2.jsonl', 'data/finetune/valid.jsonl',
    'data/finetune/test_synthetic.jsonl',
    *(f'data/finetune/{version}/{split}.jsonl'
      for version in ('v3', 'v4') for split in ('train', 'valid', 'test_synthetic')),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def normalize(text):
    return ' '.join(text.split())


def shingles(text):
    words = re.findall(r'\w+', text.casefold())
    return {tuple(words[i:i+5]) for i in range(max(0, len(words)-4))}


def screen_index():
    index = []
    for path in SCREEN_FILES:
        p = ROOT / path
        if not p.exists():
            raise ValueError(f'Missing screening file {path}')
        for line in p.read_text(encoding='utf-8').splitlines():
            if line.strip():
                row = json.loads(line)
                text = row['messages'][1]['content']
                index.append((path, shingles(text)))
    for line in (ROOT / 'data/finetune/test_real_extra.jsonl').read_text(encoding='utf-8').splitlines():
        if line.strip():
            index.append(('data/finetune/test_real_extra.jsonl', shingles(json.loads(line)['text'])))
    return index


def build_candidates(specs, manifest, source_dir, index):
    from pypdf import PdfReader
    sources = {s['file']: s for s in manifest}
    pages, seen, output = {}, set(), []
    for spec in specs:
        name, page, start, end, field, op, value, note = spec
        if name not in sources or Path(name).name != name:
            raise ValueError('Unknown source')
        source = sources[name]
        if name not in pages:
            path = source_dir / name
            if sha(path.read_bytes()) != source['sha256']:
                raise ValueError(f'Source hash mismatch: {name}')
            pages[name] = PdfReader(path)
        if type(page) is not int or not 1 <= page <= len(pages[name].pages):
            raise ValueError('Invalid page')
        text = normalize(pages[name].pages[page-1].extract_text() or '')
        if text.count(start) != 1:
            raise ValueError(f'Nonunique start: {name} page {page}')
        a = text.index(start)
        z = text.index(end, a) + len(end)
        if z < a + len(start):
            raise ValueError(f'End precedes start: {name} page {page}')
        quote = text[a:z]
        ident = sha((source['sha256'] + ':' + str(page) + ':' + quote).encode())
        if ident in seen:
            raise ValueError('Duplicate candidate')
        seen.add(ident)
        grams = shingles(quote)
        scores = [(len(grams & g) / len(grams), path) for path, g in index] if grams else []
        score, match = max(scores, default=(0.0, None))
        output.append({
            'id': ident, 'text': quote, 'source': {
                'file': name, 'url': source['url'], 'sha256': source['sha256'],
                'procedure': source['procedure'], 'page': page, 'version': source['sha256'],
                'lot': {('extra-2.pdf', 39): '1,2', ('extra-2.pdf', 41): '1,2',
                        ('extra-2.pdf', 42): '2'}.get((name, page)),
                'lot_note': 'Null means unknown or not stated in the excerpt'},
            'proposed': {'field': field, 'operator': op, 'value': value, 'note': note,
                         'modality': 'conditional' if op == 'conditional' else 'required'},
            'screen': {'max_5gram_containment': round(score, 4), 'matched_file': match,
                       'flag': score >= 0.8},
            'review_status': 'pending_human', 'rights_cleared': False,
            'training_approved': False, 'split': 'evaluation_quarantine',
        })
    return output


def main():
    parser = argparse.ArgumentParser()
    for arg in ('spec', 'manifest', 'sources', 'output'):
        parser.add_argument('--' + arg, required=True, type=Path)
    parser.add_argument('--prior-screen', action='append', default=[], type=Path,
                        help='Local previously viewed JSONL with a text field')
    args = parser.parse_args()
    out = args.output.resolve()
    if out.is_relative_to(ROOT):
        raise ValueError('Private evaluation outputs must be outside the repository')
    if out.exists():
        raise ValueError('Output directory already exists')
    index = screen_index()
    for path in args.prior_screen:
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.strip():
                index.append((path.name, shingles(json.loads(line)['text'])))
    rows = build_candidates(json.loads(args.spec.read_text(encoding='utf-8')),
                            json.loads(args.manifest.read_text(encoding='utf-8')),
                            args.sources, index)
    out.mkdir(parents=True)
    data = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in rows)
    (out / 'proposals.jsonl').write_text(data, encoding='utf-8', newline='\n')
    with (out / 'review.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['id', 'procedure', 'page', 'source_url', 'excerpt', 'proposed',
                         'decision', 'correction', 'reviewer', 'review_date'])
        for r in rows:
            writer.writerow([r['id'], r['source']['procedure'], r['source']['page'],
                             r['source']['url'], r['text'], json.dumps(r['proposed'], ensure_ascii=False),
                             'pending', '', '', ''])
    (out / 'manifest.json').write_text(json.dumps({
        'rows': len(rows), 'flagged': sum(r['screen']['flag'] for r in rows),
        'proposals_sha256': sha((out / 'proposals.jsonl').read_bytes()),
        'status': 'quarantined_pending_human_review',
    }, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
