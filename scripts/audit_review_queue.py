"""Check local PDF draft provenance and prepare an unreviewed UI queue."""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.schema import validate_target
from scripts.local_review_ui import local_path, resource_check


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf8').splitlines() if line.strip()]


def normalize(text):
    # PDF extraction often inserts spaces within words. Preserve letters and digits.
    return ''.join(re.findall(r'\w', text.casefold()))


def audit(rows, sources):
    from pypdf import PdfReader
    inventory = {(s['sha256'], s.get('procedure'), s['source_url']): s for s in sources}
    pages, seen, results = {}, set(), []
    for row in rows:
        errors = []
        ident = row.get('id')
        if not ident or ident in seen:
            errors.append('duplicate_or_missing_id')
        seen.add(ident)
        if row.get('review_status') != 'unreviewed' or row.get('training_approved') is not False:
            errors.append('review_or_training_state')
        if row.get('rights') != 'unknown':
            errors.append('unexpected_rights_state')
        key = (row.get('sha256'), row.get('procedure'), row.get('source_url'))
        source = inventory.get(key)
        if not source:
            errors.append('source_inventory_mismatch')
        if validate_target(row.get('candidate')):
            errors.append('schema_invalid')
        try:
            path = local_path(row['document_path'])
            if path not in pages:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                pages[path] = (digest, [normalize(p.extract_text() or '') for p in PdfReader(path).pages])
            digest, text_pages = pages[path]
            if digest != row.get('sha256') or (source and path != local_path(source['local_path'])):
                errors.append('file_mismatch')
            page = row.get('page')
            excerpt = normalize(row.get('excerpt') or '')
            if type(page) is not int or not 1 <= page <= len(text_pages) or not excerpt or excerpt not in text_pages[page-1]:
                errors.append('excerpt_not_on_page')
        except (OSError, ValueError, KeyError, TypeError):
            errors.append('unreadable_source')
        results.append((row, errors))
    return results


def select_queue(audited, limit):
    """Prefer breadth across types and procedures, without assigning approval."""
    remaining = [r for r, errors in audited if not errors]
    types, procedures, selected = Counter(), Counter(), []
    while remaining and len(selected) < limit:
        row = min(remaining, key=lambda r: (r['candidate'].get('expression') is None,
                                            types[r['candidate']['type']], procedures[r['procedure']], r['id']))
        remaining.remove(row)
        selected.append(row)
        types[row['candidate']['type']] += 1
        procedures[row['procedure']] += 1
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--drafts', type=Path, required=True)
    parser.add_argument('--sources', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--limit', type=int, default=24)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(ROOT) or not 1 <= args.limit <= 30:
        parser.error('Use an external output path and a limit between 1 and 30')
    resource_check(args.out.parent)
    audited = audit(read_rows(args.drafts), read_rows(args.sources))
    queue = select_queue(audited, args.limit)
    with args.out.open('x', encoding='utf8') as f:
        for row in queue:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps({'examined': len(audited), 'mechanically_valid': sum(not e for _, e in audited),
                      'errors': Counter(e for _, errors in audited for e in errors), 'queued': len(queue),
                      'types': Counter(r['candidate']['type'] for r in queue),
                      'procedures': len({r['procedure'] for r in queue}),
                      'rights': 'unknown', 'review_status': 'unreviewed', 'training_approved': False}, indent=2))


if __name__ == '__main__':
    main()
