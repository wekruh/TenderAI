import sqlite3
import unittest
from unittest.mock import patch

from app.live_scoped_qa import live_answer, display_result


class LiveScopedTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.doc = 'a' * 64
        self.other = 'b' * 64
        self.db.executescript(f"""
            create table documents(id text, procedure_id text, lot_id text, version text);
            create table pages(document_id text, page integer, text text);
            insert into documents values ('{self.doc}', 'P', null, 'v1');
            insert into pages values ('{self.doc}', 1,
              'Lot 1: Alpha\nEstimated total value: £100 excluding VAT\nLot 2: Beta\nEstimated total value: £200 excluding VAT');
        """)
        self.hits = [dict(document_id=self.doc, document_name='notice.pdf', page=1)]

    def tearDown(self):
        self.db.close()

    def test_named_lot_bound_to_own_value(self):
        result = live_answer(self.db, 'What is the estimated value for the Beta lot?', self.hits)
        self.assertEqual(result['answer'], '£200 excluding VAT')
        source = result['sources'][0]
        self.assertEqual(source['version'], 'v1')
        self.assertEqual(source['procedure_id'], 'P')
        self.assertEqual(display_result(result, self.hits)['valid_citations'], [('notice.pdf', 1)])

    def test_missing_named_lot_abstains(self):
        result = live_answer(self.db, 'What is the estimated value for the Gamma lot?', self.hits)
        self.assertTrue(result['insufficient'])
        self.assertFalse(result['sources'])

    def test_missing_lot_value_abstains(self):
        self.db.execute("update pages set text='Estimated total value: £100 excluding VAT\nLot 2: Beta'")
        result = live_answer(self.db, 'What is the estimated value for the Beta lot?', self.hits)
        self.assertTrue(result['insufficient'])

    def test_unrelated_question_keeps_existing_path(self):
        # Exercise the normal fallback even when the test host runs the scoped-only demo.
        with patch('app.live_scoped_qa.os') as runtime:
            runtime.environ = {}
            self.assertIsNone(live_answer(self.db, 'Describe the purpose of this project', self.hits))

    def test_safe_demo_never_falls_back_to_generator(self):
        with patch.dict('os.environ', TENDERAI_SCOPED_ONLY='1'):
            result = live_answer(self.db, 'Describe the purpose of this project', self.hits)
        self.assertTrue(result['insufficient'])

    def test_live_baseline_runs_before_targeted_verification(self):
        import app.live_scoped_qa as live
        with patch.object(live, 'select', wraps=live.select) as stage16, \
             patch.object(live, 'hybrid', wraps=live.hybrid) as stage17, \
             patch.object(live, 'indexed_answer', wraps=live.indexed_answer) as stage19, \
             patch.object(live, 'incremental', wraps=live.incremental) as incremental:
            live_answer(self.db, 'What is the estimated value for the Beta lot?', self.hits)
        for step in (stage16, stage17, stage19, incremental):
            step.assert_called_once()

    def test_multiple_documents_not_silently_selected(self):
        self.db.execute("insert into documents values (?, 'P', null, 'v2')", (self.other,))
        self.db.execute("insert into pages values (?, 2, 'Lot 2: Beta' || char(10) || 'Estimated total value: £300 excluding VAT')", (self.other,))
        result = live_answer(self.db, 'What is the estimated value for the Beta lot?',
                             self.hits + [dict(document_id=self.other)])
        self.assertTrue(result['insufficient'])
