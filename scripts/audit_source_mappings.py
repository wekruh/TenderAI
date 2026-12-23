"""Read-only local audit of document hashes and requirement source locations.

A text match does not validate the meaning of an extracted condition.
"""
import argparse
import hashlib
import json
import pathlib
import re
import sqlite3
import sys
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.evaluation.cases import normalize, page_text, source_documents


def compact(text):
    return re.sub(r'[^\w]', '', normalize(text))


def audit(db_path):
    manifest = {d['sha256']: d for d in source_documents().values()}
    conn = sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    documents, requirements, duplicates = [], [], defaultdict(list)
    try:
        for digest, entry in manifest.items():
            path = ROOT / entry['path']
            match = path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest
            row = conn.execute('select * from documents where id=?', (digest,)).fetchone()
            documents.append({'document': path.name, 'hash_matches': bool(match),
                              'in_database': bool(row),
                              'procedure': row['procedure_id'] if row else None,
                              'lot': row['lot_id'] if row else None,
                              'version': row['version'] if row else None})
        for row in conn.execute('select r.*,d.procedure_id as document_procedure from requirements r '
                                'left join documents d on d.id=r.document_id order by r.id'):
            entry = manifest.get(row['document_id'])
            page = None
            if entry and (ROOT / entry['path']).exists() and row['page']:
                page = page_text(ROOT / entry['path'], row['page'])
            quote = row['original_text'] or ''
            if page and quote and normalize(quote) in normalize(page):
                match = 'normalized'
            elif page and compact(quote) and compact(quote) in compact(page):
                match = 'punctuation_or_spacing_only'
            else:
                match = 'unconfirmed'
            proc = row['document_procedure']
            scope = 'unknown' if not proc else ('match' if proc == row['procedure_id'] else 'conflict')
            requirements.append({'id': row['id'], 'page': row['page'], 'quote_match': match,
                                 'procedure_match': scope})
            duplicates[(row['document_id'], row['page'], normalize(quote))].append(row['id'])
    finally:
        conn.close()
    return {'documents': documents, 'requirements': requirements,
            'quote_counts': dict(Counter(r['quote_match'] for r in requirements)),
            'duplicate_source_rows': [ids for ids in duplicates.values() if len(ids) > 1]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=pathlib.Path, default=ROOT / 'data/processed/tenderai.sqlite')
    args = parser.parse_args()
    print(json.dumps(audit(args.db), indent=2, ensure_ascii=False))
