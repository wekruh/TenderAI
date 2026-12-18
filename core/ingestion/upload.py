"""Local PDF upload ingestion. Uploaded content remains unreviewed."""
import hashlib
import io
from pathlib import Path

from pypdf import PdfReader
from core.ingestion.pipeline import ingest


def ingest_upload(db, data, filename, directory, procedure=None, lot=None, version=None):
    if not data.startswith(b'%PDF-') or len(data) > 30 * 1024 * 1024:
        raise ValueError('En fazla 30 MiB geçerli bir PDF gerekiyor.')
    if lot and not procedure:
        raise ValueError('Lot için prosedür kimliği gerekiyor.')
    reader = PdfReader(io.BytesIO(data))
    if not len(reader.pages):
        raise ValueError('PDF sayfa içermiyor.')
    digest = hashlib.sha256(data).hexdigest()
    existing = db.execute('select procedure_id,lot_id,version from documents where id=?', (digest,)).fetchone()
    if existing:
        if tuple(existing) != (procedure, lot, version):
            raise ValueError('Belge zaten var ve kapsam bilgisi farklı. Mevcut kayıt korundu.')
        return digest, len(reader.pages), False
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (digest + '.pdf')
    if not path.exists():
        with path.open('xb') as out:
            out.write(data)
    elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('Yerel dosya özeti eşleşmiyor.')
    if procedure:
        db.execute('insert or ignore into procedures(id) values(?)', (procedure,))
    if lot:
        db.execute('insert or ignore into lots(id,procedure_id) values(?,?)', (lot, procedure))
    safe_name = str(filename).replace('\\', '/').split('/')[-1]
    try:
        ingest(db, path, 'upload:' + safe_name, procedure, lot, version)
    except Exception:
        db.rollback()
        raise
    return digest, len(reader.pages), True
