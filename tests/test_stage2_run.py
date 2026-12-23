import sqlite3
import unittest
from scripts.stage2_run import make_hits


class Stage2RunnerTests(unittest.TestCase):
    def test_hits_preserve_order_and_context(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("create table pages(document_id text, page integer, text text)")
        db.executemany("insert into pages values(?,?,?)", [("d", 1, "one"), ("d", 2, "two")])
        hits = make_hits(db, [{"document_id": "d", "page": 2}, {"document_id": "d", "page": 1}], "p")
        self.assertEqual([h["context"] for h in hits], ["two", "one"])
        self.assertTrue(all(h["procedure_id"] == "p" for h in hits))
        with self.assertRaises(ValueError):
            make_hits(db, [{"document_id": "d", "page": 3}], "p")

    def test_worker_requires_monitor(self):
        import os
        from unittest.mock import patch
        from scripts.stage2_run import run
        with patch.dict(os.environ, {"TENDERAI_STAGE2_MONITORED": "0"}):
            with self.assertRaises(RuntimeError):
                run(None, None)
