"""Add missing manifest PDFs and rebuild incomplete local index entries.

Dry-run by default. --apply backs up the database and index before any writes.
Existing requirements and review states are never changed.
"""
import argparse
import hashlib
import json
import pathlib
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Procedure references found on the PDF title pages. ITO_RPA remains unlinked.
PROCEDURES = {
    'EUSPA_OP_04_25': 'EUSPA/OP/04/25',
    'Eurofound_210901_8077': '210901/8077',
    'EuroHPC_tech': 'EUROHPC/2026/OP/0004',
    'EuroHPC_admin': 'EUROHPC/2026/OP/0004',
    'EACEA_2024_OP_0003': 'EACEA/2024/OP/0003',
    'BUDG_2026_OP_0013': 'BUDG/2026/OP/0013',
    # The cover prints EC-OP/2024/OP/0024. This is the project's existing ID.
    'EC_OP_2024_OP_0024': 'OP/2024/OP/0024',
    'EFSA_2025_OP_0001': 'EFSA/2025/OP/0001',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=pathlib.Path, default=ROOT / 'data/processed/tenderai.sqlite')
    parser.add_argument('--chroma', type=pathlib.Path, default=ROOT / 'data/processed/chroma')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    db, index = args.db.resolve(), args.chroma.resolve()
    manifest = json.loads((ROOT / 'docs/SOURCE_DOCUMENTS.json').read_text())
    for entry in manifest:
        path = ROOT / entry['path']
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
            raise SystemExit(f'Missing or changed PDF: {path}')
    with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as conn:
        current = dict(conn.execute('select id,procedure_id from documents'))
    missing = [e for e in manifest if e['sha256'] not in current]
    links = [e for e in manifest if e['sha256'] in current and current[e['sha256']] is None
             and pathlib.Path(e['path']).stem in PROCEDURES]
    print('Missing PDFs:', [pathlib.Path(e['path']).stem for e in missing], flush=True)
    print('Missing links:', [pathlib.Path(e['path']).stem for e in links], flush=True)
    if not args.apply:
        print('Dry run. Use --apply to back up and update local derived data.')
        return

    backup_root = db.parent / 'source-sync-backups'
    backup_root.mkdir(mode=0o700, exist_ok=True)
    backup = pathlib.Path(tempfile.mkdtemp(prefix=datetime.now().strftime('%Y%m%d-%H%M%S-'), dir=backup_root))
    with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as source:
        with sqlite3.connect(backup / db.name) as dest:
            source.backup(dest)
    if index.exists():
        shutil.copytree(index, backup / 'chroma')
    print('Backup:', backup, flush=True)

    from core.ingestion.pipeline import ingest
    import chromadb
    from sentence_transformers import SentenceTransformer
    from core.retrieval.search import MODEL

    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    conn.execute('pragma foreign_keys=on')
    try:
        for entry in [*missing, *links]:
            path = ROOT / entry['path']
            procedure = PROCEDURES.get(path.stem)
            if procedure:
                conn.execute('insert or ignore into procedures(id,title) values(?,?)', (procedure, procedure))
            if entry in missing:
                ingest(conn, path, entry['url'], procedure_id=procedure)
            if procedure:
                conn.execute("update documents set procedure_id=?,verification_status=? "
                             "where id=? and (procedure_id is null or procedure_id=?)",
                             (procedure, 'procedure_matched_lot_unverified', entry['sha256'], procedure))
            conn.commit()
        client = chromadb.PersistentClient(path=str(index))
        collection = client.get_or_create_collection('tender_chunks', metadata={'hnsw:space': 'cosine'})
        encoder = None
        for entry in manifest:
            did = entry['sha256']
            rows = conn.execute('select c.*,d.procedure_id,d.lot_id,d.version from chunks c '
                                'join documents d on d.id=c.document_id where c.document_id=?', (did,)).fetchall()
            indexed = collection.get(where={'document_id': did}, include=[])['ids']
            missing_ids = set(r['id'] for r in rows) - set(indexed)
            rows = [r for r in rows if r['id'] in missing_ids]
            if not rows:
                continue
            if encoder is None:
                encoder = SentenceTransformer(MODEL)
            for i in range(0, len(rows), 64):
                batch = rows[i:i+64]
                vectors = encoder.encode([r['text'] for r in batch], normalize_embeddings=True).tolist()
                metadata = []
                for row in batch:
                    item = {k: row[k] for k in ('document_id', 'page', 'strategy', 'parent_id',
                                                'procedure_id', 'lot_id', 'version') if row[k] is not None}
                    metadata.append(item)
                collection.upsert(ids=[r['id'] for r in batch], documents=[r['text'] for r in batch],
                                  embeddings=vectors, metadatas=metadata)
            print('Indexed:', pathlib.Path(entry['path']).stem, len(rows), flush=True)
        print('Source sync complete. Existing review records were preserved.', flush=True)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
