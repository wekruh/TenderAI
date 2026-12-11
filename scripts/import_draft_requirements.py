"""Import labelled fine-tuning excerpts as clearly marked, unreviewed drafts."""
import argparse
import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from database.store import DB, initialize  # noqa: E402
from finetune.real_test import DRAFT, REAL, load_extra  # noqa: E402
from finetune.schema import validate_target  # noqa: E402

ORIGIN = 'ai_draft_from_finetune_test_set'
STATUS = 'machine_extracted'


def _load_records():
    records = [dict(x) for x in REAL + load_extra()]
    excluded_ids = set()
    excluded_path = ROOT / 'data/finetune/excluded_real.json'
    if excluded_path.exists():
        excluded_ids = {x['id'] for x in json.loads(excluded_path.read_text(encoding='utf-8'))['excluded']}
    # Excluded scoring examples retain their gold target in the archived base
    # predictions. Include only IDs explicitly listed in excluded_real.json.
    if excluded_ids:
        predictions = ROOT / 'results/finetune/base/test_real_predictions.jsonl'
        if predictions.exists():
            for line in predictions.read_text(encoding='utf-8').splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                meta = row.get('metadata') or {}
                if meta.get('id') not in excluded_ids:
                    continue
                content = row.get('input', '')
                text = content.split('Excerpt:\n', 1)[-1].strip()
                records.append({
                    'id': meta['id'], 'procedure': meta['procedure'],
                    'document': meta['document'], 'page': meta['page'], 'text': text,
                    'target': row['reference'], 'note': meta.get('note'),
                    'review': meta.get('review'), 'excluded_from_scoring': True,
                })
    return records


def _document_ids():
    sources = json.loads((ROOT / 'docs/SOURCE_DOCUMENTS.json').read_text(encoding='utf-8'))
    return {pathlib.Path(x['path']).stem: x['sha256'] for x in sources}


def _same(row, values):
    return all(row[k] == v for k, v in values.items())


def import_drafts(db_path=DB, dry_run=False):
    """Import records; dry runs use read-only SQLite and make no changes."""
    db_path = pathlib.Path(db_path)
    if dry_run:
        if not db_path.is_file():
            raise FileNotFoundError(f'database does not exist: {db_path}')
        conn = sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)
        conn.row_factory = sqlite3.Row
    else:
        conn = initialize(db_path)
    counts = {'inserted': 0, 'updated': 0, 'unchanged': 0, 'skipped': 0, 'protected': 0}
    per_procedure = {}
    try:
        tables = {row['name'] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'requirements' not in tables or 'documents' not in tables:
            raise RuntimeError('database must be initialized with requirements and documents tables')
        columns = {row['name'] for row in conn.execute('PRAGMA table_info(requirements)')}
        dids = _document_ids()
        known_documents = {r['id'] for r in conn.execute('SELECT id FROM documents')}
        pending = []
        for ex in _load_records():
            ident = ex.get('id')
            target = ex.get('target')
            errors = validate_target(target)
            if errors:
                print(f"SKIP {ident}: invalid target: {'; '.join(errors)}")
                counts['skipped'] += 1
                continue
            doc_name = pathlib.Path(ex.get('document', '')).stem
            document_id = dids.get(doc_name)
            if not document_id or document_id not in known_documents:
                print(f'SKIP {ident}: document {ex.get("document")!r} does not resolve to an existing documents.id')
                counts['skipped'] += 1
                continue
            procedure_id, page, text = ex.get('procedure'), ex.get('page'), ex.get('text')
            if not procedure_id or not isinstance(page, int) or not text:
                print(f'SKIP {ident}: missing procedure, page, or original text')
                counts['skipped'] += 1
                continue
            expr = target['expression']
            metadata = {
                'origin': ORIGIN, 'excerpt_id': ident, 'type': target['type'],
                'scope': target['scope'], 'mandatory': target['mandatory'],
                'note': ex.get('note'), 'excluded_from_scoring': bool(ex.get('excluded_from_scoring')),
                'source_review': ex.get('review') or DRAFT,
            }
            values = {
                'procedure_id': procedure_id, 'document_id': document_id, 'page': page,
                'original_text': text, 'target': target['scope'],
                'mandatory_status': target['mandatory'],
                'expression_json': json.dumps(expr, ensure_ascii=False, sort_keys=True) if expr is not None else None,
                'verification_status': STATUS,
                'metadata_json': json.dumps(metadata, ensure_ascii=False, sort_keys=True),
            }
            pending.append((f'draft:{ident}', values))

        for ident, values in pending:
            existing = conn.execute('SELECT * FROM requirements WHERE id=?', (ident,)).fetchone()
            try:
                existing_metadata = json.loads(existing['metadata_json'] or '{}') if existing and 'metadata_json' in columns else {}
            except (TypeError, ValueError):
                existing_metadata = {}
            owned = (ident.startswith('draft:') and existing is not None
                     and existing['verification_status'] == STATUS
                     and existing_metadata.get('origin') == ORIGIN)
            if existing and not owned:
                print(f'PROTECT {ident}: existing row is not an importer-owned machine draft')
                counts['protected'] += 1
                continue
            if existing:
                comparable = {key: value for key, value in values.items() if key in columns}
                if _same(existing, comparable):
                    counts['unchanged'] += 1
                    continue
                counts['updated'] += 1
            else:
                counts['inserted'] += 1
            per_procedure[values['procedure_id']] = per_procedure.get(values['procedure_id'], 0) + 1
            if not dry_run:
                conn.execute('INSERT OR IGNORE INTO procedures(id) VALUES(?)', (values['procedure_id'],))
                if existing:
                    writable = {key: value for key, value in values.items() if key in columns}
                    assignments = ', '.join(f'{key}=?' for key in writable)
                    conn.execute(f'UPDATE requirements SET {assignments} WHERE id=?', (*writable.values(), ident))
                else:
                    writable = {key: value for key, value in values.items() if key in columns}
                    fields = ['id', *writable]
                    conn.execute(
                        f"INSERT INTO requirements({','.join(fields)}) VALUES({','.join('?' for _ in fields)})",
                        (ident, *writable.values()),
                    )
        if not dry_run:
            conn.commit()
    except Exception:
        if not dry_run:
            conn.rollback()
        raise
    finally:
        conn.close()
    print(('DRY RUN ' if dry_run else '') + 'Draft requirement import: ' + ', '.join(f'{k}={v}' for k, v in counts.items()))
    if per_procedure:
        print('Changes per procedure:')
        for procedure, count in sorted(per_procedure.items()):
            print(f'  {procedure}: {count}')
    return counts, per_procedure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=pathlib.Path, default=DB, help=f'SQLite DB path (default: {DB})')
    parser.add_argument('--dry-run', action='store_true', help='report changes without modifying the database')
    args = parser.parse_args()
    import_drafts(args.db, args.dry_run)


if __name__ == '__main__':
    main()
