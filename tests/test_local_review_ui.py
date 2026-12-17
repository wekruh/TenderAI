"""Exercise the local review interface using temporary synthetic fixtures only."""
import hashlib
import http.client
import importlib.util
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from scripts.local_review_ui import ReviewStore, load_candidates, make_server


class ReviewUITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pdf = self.root / 'fixture.pdf'
        self.pdf.write_bytes(b'%PDF-1.4\nfixture')
        self.sha = hashlib.sha256(self.pdf.read_bytes()).hexdigest()
        self.candidate = {'type': 'other', 'scope': 'unknown', 'mandatory': 'unclear', 'expression': None}
        self.rows = {'fixture': {'id': 'fixture', 'document': 'fixture', 'procedure': 'test',
                     'page': 1, 'excerpt': '<script>untrusted</script>', 'source_url': 'https://example.org',
                     'candidate': self.candidate, '_path': self.pdf, 'sha256': self.sha,
                     '_fingerprint': 'fixture-fingerprint'}}
        self.store = ReviewStore(self.root / 'reviews.sqlite')
        self.server = make_server(self.rows, self.store, check=lambda _: None)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.read().decode('utf-8', errors='replace')
        finally:
            conn.close()

    def test_draft_decision_resume_and_conflict(self):
        status, page = self.request('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn('&lt;script&gt;untrusted&lt;/script&gt;', page)
        self.assertIn('Reviewed 0/1', page)
        token = re.search(r'name="token" value="([^"]+)"', page).group(1)
        data = {'token': token, 'id': 'fixture', 'revision': 0, 'reviewer': 'fixture reviewer',
                'candidate': json.dumps(self.candidate), 'notes': 'fixture draft'}
        status, body = self.request('POST', '/draft', json.dumps(data), {'Content-Type': 'application/json'})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)['revision'], 1)
        self.assertEqual(self.request('POST', '/draft', json.dumps(data))[0], 409)
        data.update(revision=1, status='edited')
        self.assertEqual(self.request('POST', '/decision', urlencode(data))[0], 303)
        draft, decision = ReviewStore(self.root / 'reviews.sqlite').get('fixture-fingerprint', self.candidate)
        self.assertEqual(draft['notes'], 'fixture draft')
        self.assertEqual(decision['status'], 'edited')
        self.assertEqual(self.store.last(), 'fixture')
        self.assertIn('Reviewed 1/1', self.request('GET', '/')[1])

    def test_reject_unsafe_requests_and_invalid_approval(self):
        _, page = self.request('GET', '/')
        token = re.search(r'name="token" value="([^"]+)"', page).group(1)
        self.assertEqual(self.request('GET', '/', headers={'Host': 'evil.example'})[0], 403)
        data = {'token': 'wrong', 'id': 'fixture', 'revision': 0, 'reviewer': 'fixture reviewer',
                'candidate': '{}', 'notes': '', 'status': 'approved'}
        self.assertEqual(self.request('POST', '/decision', urlencode(data))[0], 403)
        data['token'] = token
        self.assertEqual(self.request('POST', '/decision', urlencode(data))[0], 409)
        data['candidate'] = json.dumps(self.candidate)
        data['reviewer'] = ''
        self.assertEqual(self.request('POST', '/decision', urlencode(data))[0], 409)
        self.assertEqual(self.request('POST', '/draft', json.dumps(data),
                                      {'Origin': 'http://evil.example'})[0], 403)
        self.pdf.write_bytes(b'changed')
        self.assertEqual(self.request('GET', '/pdf?id=fixture')[0], 409)

    @unittest.skipUnless(importlib.util.find_spec('pypdf'), 'pypdf unavailable')
    def test_manifest_verifies_pdf_and_page(self):
        from pypdf import PdfWriter
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        with self.pdf.open('wb') as f:
            writer.write(f)
        row = {k: v for k, v in self.rows['fixture'].items() if not k.startswith('_')}
        row.update(document_path=str(self.pdf), review_status='unreviewed', sha256=hashlib.sha256(self.pdf.read_bytes()).hexdigest())
        manifest = self.root / 'candidates.jsonl'
        manifest.write_text(json.dumps(row), encoding='utf-8')
        self.assertIn('fixture', load_candidates(manifest))
        row['page'] = 2
        manifest.write_text(json.dumps(row), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'invalid page'):
            load_candidates(manifest)
