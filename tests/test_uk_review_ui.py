"""Synthetic-only tests for local UK review decisions."""
import hashlib
import http.client
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from scripts.local_review_ui import make_server
from scripts.uk_review_ui import LICENSE, UkReviewStore, load_uk_candidates
from scripts.uk_review_simple import expression_tr, interpretation, load_translations


class UkReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        text = 'Bidders must demonstrate a current ratio of 1.2 or more. <script>alert(1)</script>'
        ocid = 'ocds-h6vhtk-123abc'
        ident = hashlib.sha256((ocid + '\n' + text).encode()).hexdigest()
        source = dict(ocid=ocid, release_id='fixture', release_date='2024-01-01',
                      json_pointer='/tender/selectionCriteria/criteria/0/description',
                      archive_url='https://data.open-contracting.org/en/publication/41/download?name=2024.jsonl.gz',
                      archive_registry='https://data.open-contracting.org/en/publication/41', archive_line=1,
                      compiled_record_sha256='a'*64, license=LICENSE,
                      record_url='https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?ocid=' + ocid)
        self.manifest = root / 'source.jsonl'
        self.manifest.write_text(json.dumps(dict(id=ident, text=text, source=source)), encoding='utf8')
        self.ident, self.rows = ident, load_uk_candidates(self.manifest)
        self.db = root / 'review.sqlite'
        self.store = UkReviewStore(self.db, self.rows)
        self.server = make_server(self.rows, self.store, check=lambda _: None)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method, path, body=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        try:
            conn.request(method, path, body=body)
            response = conn.getresponse()
            return response.status, response.read().decode('utf8')
        finally:
            conn.close()

    def test_render_and_persist_feedback(self):
        status, page = self.request('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', page)
        self.assertIn('İngilizce kaynak', page)
        self.assertIn('Türkçe çeviri', page)
        self.assertIn('Modelin yorumu', page)
        self.assertIn('Evet doğru', page)
        self.assertEqual(self.request('GET', '/pdf?id=' + self.ident)[0], 404)
        token = re.search(r'name="token" value="([^"]+)"', page).group(1)
        data = dict(token=token, id=self.ident, revision=0, note='fixture')
        fingerprint = self.rows[self.ident]['_fingerprint']
        for answer in ('yes', 'no', 'unsure', 'edited'):
            data.update(revision=(self.store.feedback().get(fingerprint) or {}).get('revision', 0), answer=answer)
            self.assertEqual(self.request('POST', '/feedback', urlencode(data))[0], 303)
            self.assertEqual(self.store.feedback()[fingerprint]['answer'], answer)
            self.assertEqual(self.request('GET', '/complete')[0], 200)
        self.assertEqual(UkReviewStore(self.db, self.rows).feedback()[fingerprint]['answer'], 'edited')
        self.assertFalse(self.store.reviewed_fingerprints())

    def test_invalid_evidence_and_approval_fail_closed(self):
        _, page = self.request('GET', '/')
        token = re.search(r'name="token" value="([^"]+)"', page).group(1)
        data = dict(token=token, id=self.ident, revision=0, note='', answer='edited')
        self.assertEqual(self.request('POST', '/feedback', urlencode(data))[0], 409)
        data['answer'] = 'approved'
        self.assertEqual(self.request('POST', '/feedback', urlencode(data))[0], 409)
        self.assertEqual(self.request('POST', '/decision', urlencode(data))[0], 403)
        data['token'] = 'invalid'
        self.assertEqual(self.request('POST', '/feedback', urlencode(data))[0], 403)

    def test_model_translation_preserves_operators_and_source_hash(self):
        expr = {'op': 'or', 'args': [{'op': 'gt', 'field': 'current_ratio', 'value': 1.2},
                                    {'op': 'le', 'field': 'similar_projects', 'value': 3, 'window_years': 2}]}
        text = expression_tr(expr)
        self.assertIn('daha fazla 1.2', text)
        self.assertIn(' VEYA ', text)
        self.assertIn('en fazla 3', text)
        row = self.rows[self.ident]
        path = Path(self.tmp.name) / 'translations.jsonl'
        translation = dict(id=self.ident, source_text_sha256='wrong', translation_tr='Çeviri',
                           language='tr', status='ai_translation_unreviewed')
        path.write_text(json.dumps(translation), encoding='utf8')
        self.assertEqual(load_translations(path, self.rows), {})

    def test_source_only_loader_rejects_unsafe_metadata(self):
        row = json.loads(self.manifest.read_text(encoding='utf8'))
        row['source']['record_url'] = 'https://evil.example/'
        self.manifest.write_text(json.dumps(row), encoding='utf8')
        with self.assertRaises(ValueError):
            load_uk_candidates(self.manifest)
