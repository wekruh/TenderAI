import sqlite3
import unittest
from scripts.stage2_run import make_hits


class Stage4InputTests(unittest.TestCase):
    def test_retrieval_page_context(self):
        db = sqlite3.connect(":memory:")
        try:
            db.execute("create table pages(document_id text, page integer, text text)")
            db.execute("insert into pages values ('doc', 2, 'clause')")
            hit = make_hits(db, [{"document_id": "doc", "page": 2}], "proc")[0]
            self.assertEqual((hit["text"], hit["procedure_id"]), ("clause", "proc"))
        finally:
            db.close()

    def test_missing_page_rejected(self):
        db = sqlite3.connect(":memory:")
        try:
            db.execute("create table pages(document_id text, page integer, text text)")
            with self.assertRaises(ValueError):
                make_hits(db, [{"document_id": "doc", "page": 2}], "proc")
        finally:
            db.close()
