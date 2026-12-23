import json
import gc
import pathlib
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.decision_engine.validated import assess_requirement
from database.store import initialize
from scripts.import_draft_requirements import import_drafts


class ImportDraftRequirementsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / 'test.sqlite'
        conn = initialize(self.db)
        sources = json.loads((ROOT / 'docs/SOURCE_DOCUMENTS.json').read_text(encoding='utf-8'))
        for source in sources:
            conn.execute('INSERT INTO documents(id,source_url,verification_status) VALUES(?,?,?)',
                         (source['sha256'], 'https://example.test/source', 'unreviewed'))
        # A reviewed row that collides with an importer ID must be protected.
        conn.execute("INSERT INTO procedures(id) VALUES('EUROHPC/2026/OP/0004')")
        conn.execute('''INSERT INTO requirements(id,procedure_id,document_id,page,original_text,target,
                       mandatory_status,expression_json,verification_status,metadata_json)
                       VALUES(?,?,?,?,?,?,?,?,?,?)''',
                     ('draft:hpc_eu_team', 'EUROHPC/2026/OP/0004',
                      '56950d230faf8e176b8c0d7c5f79fb8d5314593c8a8f8856f50fbc8a1c5a7729',
                      19, 'Human-reviewed source text', 'staff', 'mandatory', None,
                      'human_verified', '{"reviewer":"human"}'))
        conn.execute('''INSERT INTO requirements(id,procedure_id,document_id,page,original_text,target,
                       mandatory_status,expression_json,verification_status,metadata_json)
                       VALUES(?,?,?,?,?,?,?,?,?,?)''',
                     ('human:kept', 'EUROHPC/2026/OP/0004',
                      '56950d230faf8e176b8c0d7c5f79fb8d5314593c8a8f8856f50fbc8a1c5a7729',
                      20, 'Other human row', 'company', 'mandatory', None,
                      'human_verified', None))
        conn.execute('''INSERT INTO requirements(id,procedure_id,document_id,page,original_text,target,
                       mandatory_status,expression_json,verification_status,metadata_json)
                       VALUES(?,?,?,?,?,?,?,?,?,?)''',
                     ('draft:hpc_f1', 'EUROHPC/2026/OP/0004',
                      '56950d230faf8e176b8c0d7c5f79fb8d5314593c8a8f8856f50fbc8a1c5a7729',
                      17, 'Unrelated machine draft', 'company', 'mandatory', None,
                      'machine_extracted', '{"origin":"other_importer"}'))
        conn.commit()
        conn.close()

    def tearDown(self):
        gc.collect()
        self.tmp.cleanup()

    def _rows(self):
        with sqlite3.connect(self.db) as conn:
            conn.row_factory = sqlite3.Row
            return conn.execute('SELECT * FROM requirements ORDER BY id').fetchall()

    def test_import_is_idempotent_and_protects_human_rows(self):
        with redirect_stdout(StringIO()):
            first, _ = import_drafts(self.db)
            second, _ = import_drafts(self.db)
        self.assertEqual(first['inserted'], 21)
        self.assertEqual(first['protected'], 2)
        self.assertEqual(second['inserted'], 0)
        self.assertEqual(second['updated'], 0)
        self.assertEqual(second['unchanged'], 21)
        rows = {row['id']: row for row in self._rows()}
        self.assertEqual(rows['draft:hpc_eu_team']['original_text'], 'Human-reviewed source text')
        self.assertEqual(rows['draft:hpc_eu_team']['verification_status'], 'human_verified')
        self.assertEqual(rows['human:kept']['original_text'], 'Other human row')
        self.assertEqual(rows['human:kept']['verification_status'], 'human_verified')
        self.assertEqual(rows['draft:hpc_f1']['original_text'], 'Unrelated machine draft')
        self.assertEqual(json.loads(rows['draft:hpc_f1']['metadata_json'])['origin'], 'other_importer')

    def test_excluded_scoring_excerpt_is_still_imported(self):
        with sqlite3.connect(self.db) as conn:
            conn.execute("DELETE FROM requirements WHERE id='draft:hpc_f1'")
        with redirect_stdout(StringIO()):
            import_drafts(self.db)
        rows = {row['id']: row for row in self._rows()}
        metadata = json.loads(rows['draft:hpc_f1']['metadata_json'])
        self.assertTrue(metadata['excluded_from_scoring'])
        self.assertEqual(metadata['origin'], 'ai_draft_from_finetune_test_set')

    def test_null_expression_remains_unknown_and_not_human_verified(self):
        with redirect_stdout(StringIO()):
            import_drafts(self.db)
        rows = {row['id']: row for row in self._rows()}
        row = rows['draft:eacea_training']
        self.assertIsNone(row['expression_json'])
        self.assertNotEqual(row['verification_status'], 'human_verified')
        result = assess_requirement(dict(row), facts={})
        self.assertEqual(result['status'], 'unknown')

    def test_dry_run_does_not_change_database(self):
        before = len(self._rows())
        with redirect_stdout(StringIO()):
            counts, _ = import_drafts(self.db, dry_run=True)
        self.assertEqual(counts['inserted'], 21)
        self.assertEqual(counts['protected'], 2)
        self.assertEqual(len(self._rows()), before)


if __name__ == '__main__':
    unittest.main()
