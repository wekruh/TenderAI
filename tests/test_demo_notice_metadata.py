import json
import os
import sqlite3
import unittest
from unittest.mock import MagicMock, patch

from app.notice_details import notice_facts, render_notice
from database.demo_notices import CATALOG, demo_notice_metadata, seed_demo_notices


class DemoNoticeMetadataTests(unittest.TestCase):
    def setUp(self):
        mode = patch.dict(os.environ, {'TENDERAI_ADDITIONAL_TOOLS': '1'})
        mode.start()
        self.addCleanup(mode.stop)

    def test_seed_is_idempotent_and_preserves_notice_sample(self):
        conn = sqlite3.connect(':memory:')
        self.addCleanup(conn.close)
        conn.row_factory = sqlite3.Row
        conn.executescript('''create table procedures(id text primary key, title text, country text);
            create table demo_notice_metadata(procedure_id text primary key, metadata_json text not null);
            create table notices(id text primary key);
            insert into notices values ('existing');''')
        seed_demo_notices(conn)
        seed_demo_notices(conn)
        records = demo_notice_metadata(conn)
        self.assertEqual(len(records), 3)
        self.assertEqual(conn.execute('select count(*) from notices').fetchone()[0], 1)
        self.assertEqual(records['EUSPA/OP/04/25']['notice_number'], '779608-2025')
        self.assertEqual(records['OP/2024/OP/0024']['official_reference'], 'EC-OP/2024/OP/0024')
        for record in records.values():
            self.assertTrue(record['xml_url'].startswith('https://ted.europa.eu/'))
            self.assertTrue(record['deadline_source'].startswith('https://'))

    def test_known_facts_are_visible_and_technical_details_are_collapsed(self):
        for record in json.loads(CATALOG.read_text(encoding='utf-8')):
            with self.subTest(procedure=record['procedure_id']):
                procedure = {'id': record['procedure_id'], 'demo_metadata': record}
                facts = dict(notice_facts(procedure, {}, None))
                self.assertEqual(facts['Buyer'], record['buyer'])
                self.assertEqual(facts['Deadline'], record['deadline'])
                ui = MagicMock()
                render_notice(ui, procedure, {}, None, [{
                    'id': 'example', 'source_url': 'https://example.org', 'pages': 5,
                    'version': None, 'lot_id': None, 'verification_status': 'procedure_matched_lot_unverified'
                }], 2)
                ui.link_button.assert_any_call('Open TED notice', record['notice_url'])
                rows = ui.dataframe.call_args.args[0]
                self.assertEqual(set(rows[0]), {'Document', 'Pages', 'Source'})
                ui.expander.assert_called_once_with('Details · procedure and document references')

    def test_missing_fields_are_available_in_details(self):
        ui = MagicMock()
        render_notice(ui, {'id': 'other'}, {}, None, [], 0)
        self.assertIn('Buyer: Unknown', [call.args[0] for call in ui.text.call_args_list])
