"""Fetch pinned public sources or assemble externally authored V10 QA seeds.

No document text or QA data is committed by this tool. Source permissions and
semantic labels require separate review before a training run.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'docs' / 'V10_SOURCE_CATALOG.json'


def external(path):
    path = Path(path).resolve()
    if path == ROOT or ROOT in path.parents:
        raise ValueError('Use a directory outside the repository for documents and QA data')
    return path


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def fetch(directory, catalog):
    directory = external(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for key, source in catalog['sources'].items():
        url = urlparse(source['source_url'])
        if (url.scheme != 'https' or url.hostname != 'www.euspa.europa.eu'
                or not url.path.startswith('/sites/default/files/')):
            raise ValueError(f'{key}: unexpected source URL')
        target = directory / (source['sha256'] + '.pdf')
        if target.exists():
            if sha256(target.read_bytes()) != source['sha256']:
                raise ValueError(f'{key}: existing file hash mismatch')
            continue
        with urlopen(Request(source['source_url'], headers={'User-Agent': 'TenderAI-source-audit/1'}),
                     timeout=60) as response:
            data = response.read(40 * 1024 * 1024 + 1)
        if len(data) > 40 * 1024 * 1024 or not data.startswith(b'%PDF') or sha256(data) != source['sha256']:
            raise ValueError(f'{key}: downloaded PDF failed size, format or hash check')
        with target.open('xb') as stream:
            stream.write(data)


def assemble(seeds, documents, output, catalog):
    from finetune.qa_v10_data import prepare

    documents, output = external(documents), external(output)
    if output.exists():
        raise ValueError('Output directory must be new')
    rows = [json.loads(line) for line in Path(seeds).read_text(encoding='utf8').splitlines() if line.strip()]
    sources = {}
    grouped = {'train': [], 'valid': []}
    for seed in rows:
        source = catalog['sources'][seed['source_key']]
        if source['permission'] != 'permitted':
            raise ValueError('Source permission is unresolved')
        path = documents / (source['sha256'] + '.pdf')
        if not path.is_file() or sha256(path.read_bytes()) != source['sha256']:
            raise ValueError('Missing or changed source PDF')
        split = seed['split']
        if split not in grouped:
            raise ValueError('Expected train or valid split')
        row = {k: seed[k] for k in ('id', 'question', 'answer', 'evidence_quote', 'page', 'answerable')}
        row.update({k: source[k] for k in ('document', 'procedure', 'sha256', 'source_url', 'license')})
        row.update(split=split, review_status='unreviewed', lot=seed.get('lot', 'unspecified'),
                   version=seed.get('version', 'published-specification'))
        grouped[split].append(row)
        sources[source['sha256']] = {k: source[k] for k in ('source_url', 'license', 'permission')}
        sources[source['sha256']]['file'] = str(path)
    output.mkdir(parents=True)
    for split, records in grouped.items():
        (output / (split + '.jsonl')).write_text(
            ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in records), encoding='utf8')
    audit = {'sources': sources, 'excluded_procedures': catalog['excluded_procedures'],
             'permission_note': catalog['scope'] + ' ' + catalog['permission_notice']}
    (output / 'audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf8')
    hashes = {name: sha256((output / name).read_bytes()) for name in ('train.jsonl', 'valid.jsonl', 'audit.json')}
    (output / 'hashes.json').write_text(json.dumps(hashes, indent=2), encoding='utf8')
    train, valid = prepare(output, hashes)
    print(f'Validated {len(train)} train and {len(valid)} validation rows. Independent authorization remains required.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    download = commands.add_parser('fetch')
    download.add_argument('--documents', required=True, type=Path)
    build = commands.add_parser('assemble')
    build.add_argument('--documents', required=True, type=Path)
    build.add_argument('--seeds', required=True, type=Path)
    build.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    catalog = json.loads(CATALOG.read_text(encoding='utf8'))
    if args.command == 'fetch':
        fetch(args.documents, catalog)
    else:
        assemble(args.seeds, args.documents, args.output, catalog)


if __name__ == '__main__':
    main()
