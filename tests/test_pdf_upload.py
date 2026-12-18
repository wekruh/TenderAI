import io
from pathlib import Path
import tempfile
import unittest

from pypdf import PdfWriter

from core.ingestion.upload import ingest_upload
from database.store import initialize


class PdfUploadTests(unittest.TestCase):
    def test_local_ingestion_and_duplicate_scope(self):
        buffer = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.write(buffer)
        with tempfile.TemporaryDirectory() as directory:
            db = initialize(Path(directory) / 'test.sqlite')
            try:
                target = Path(directory) / 'uploads'
                digest, pages, added = ingest_upload(db, buffer.getvalue(), '../test.pdf', target, 'P', 'L')
                self.assertTrue(added)
                self.assertEqual(pages, 1)
                self.assertTrue((target / (digest + '.pdf')).is_file())
                self.assertFalse(ingest_upload(db, buffer.getvalue(), 'test.pdf', target, 'P', 'L')[2])
                with self.assertRaises(ValueError):
                    ingest_upload(db, buffer.getvalue(), 'test.pdf', target, 'OTHER')
                row = db.execute('select verification_status from documents where id=?', (digest,)).fetchone()
                self.assertEqual(row[0], 'unreviewed')
            finally:
                db.close()

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            ingest_upload(None, b'not a PDF', 'test.pdf', '.')
        with self.assertRaises(ValueError):
            ingest_upload(None, b'%PDF-1.7', 'test.pdf', '.', lot='L')


if __name__ == '__main__':
    unittest.main()
