"""Independently verify unreviewed UK candidates against the OCP 2024 archive."""
import argparse
import gzip
import hashlib
import json
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.local_review_ui import resource_check

ARCHIVE = 'https://data.open-contracting.org/en/publication/41/download?name=2024.jsonl.gz'


def pointer_value(obj, pointer):
    if not isinstance(pointer, str) or not pointer.startswith('/'):
        raise ValueError('Invalid JSON pointer')
    for part in pointer[1:].split('/'):
        part = part.replace('~1', '/').replace('~0', '~')
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj


def verify(rows, archive_stream):
    by_line = defaultdict(list)
    errors = []
    for row in rows:
        source = row.get('source') or {}
        line = source.get('archive_line')
        if (type(line) is not int or line < 1 or source.get('archive_url') != ARCHIVE
                or row.get('review_status') != 'unreviewed' or row.get('training_approved') is not False):
            errors.append((row.get('id'), 'invalid_metadata'))
        else:
            by_line[line].append(row)
    if not by_line:
        return errors
    for number, raw in enumerate(archive_stream, 1):
        if number not in by_line:
            continue
        for row in by_line.pop(number):
            s = row['source']
            try:
                record = json.loads(raw)
                value = pointer_value(record, s['json_pointer'])
                text = ' '.join(value.split())
                ident = hashlib.sha256((s['ocid'] + '\n' + s['json_pointer'] + '\n' + text).encode()).hexdigest()
                if (hashlib.sha256(raw).hexdigest() != s['compiled_record_sha256']
                        or record.get('ocid') != s['ocid'] or record.get('id') != s['release_id']
                        or record.get('date') != s['release_date'] or text != row['text']
                        or ident != row['id']):
                    errors.append((row['id'], 'record_mismatch'))
            except (KeyError, IndexError, TypeError, ValueError, AttributeError):
                errors.append((row['id'], 'pointer_or_record_invalid'))
        if not by_line:
            break
    for pending in by_line.values():
        errors.extend((r['id'], 'line_not_found') for r in pending)
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidates', type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--archive', type=Path, help='Local gzip archive')
    source.add_argument('--fetch', action='store_true', help='Stream the public OCP archive')
    args = parser.parse_args()
    resource_check(args.candidates.parent)
    rows = [json.loads(line) for line in args.candidates.read_text(encoding='utf8').splitlines() if line.strip()]
    with (urllib.request.urlopen(ARCHIVE, timeout=60) if args.fetch else args.archive.open('rb')) as raw:
        with gzip.GzipFile(fileobj=raw) as archive:
            errors = verify(rows, archive)
    print(json.dumps({'checked': len(rows), 'matched': len(rows) - len(errors), 'errors': errors}, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
