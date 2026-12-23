import importlib.util
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

if not all(importlib.util.find_spec(name) for name in ('streamlit',)):
    raise unittest.SkipTest('Optional packages are not installed: streamlit')

from scripts.offline_search_backup import search_pages


class OfflineSearchTests(unittest.TestCase):
    def test_read_only_ranked_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "demo.sqlite"
            with closing(sqlite3.connect(db)) as c:
                c.executescript("""
                    CREATE TABLE documents(id TEXT, procedure_id TEXT, source_url TEXT);
                    CREATE TABLE chunks(id TEXT, document_id TEXT, page INTEGER,
                                        text TEXT, strategy TEXT);
                    INSERT INTO documents VALUES ('a','P1','local:source');
                    INSERT INTO chunks VALUES ('1','a',3,'turnover financial threshold','fixed');
                    INSERT INTO chunks VALUES ('2','a',4,'staff experience','fixed');
                    INSERT INTO chunks VALUES ('3','a',5,'turnover','section');
                """)
                c.commit()
            rows = search_pages(db, "turnover")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][0][:2], ("a", 3))
            self.assertEqual(search_pages(db, ""), [])
            with closing(sqlite3.connect(db)) as c:
                self.assertEqual(c.execute("SELECT count(*) FROM chunks").fetchone()[0], 3)
