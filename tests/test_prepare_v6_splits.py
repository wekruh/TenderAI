"""Offline tests for V6 source screening and proposed splits."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.prepare_v6_splits import audit, similar, shingles


class PreparationTests(unittest.TestCase):
    def test_screen_and_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows, pages = [], {}
            texts = [
                'A supplier must provide three comparable projects within the preceding five years of operation.',
                'The contractor shall provide access to secure premises during all normal working hours.',
                'The service provider must deliver a detailed incident report within two business days.',
                'The tenderer shall maintain professional indemnity insurance throughout the contract period.',
                'A supplier must provide three comparable projects within the preceding five years of operation.',
            ]
            for i, text in enumerate(texts):
                path = root / f'{i}.pdf'
                data = f'pdf-{i}'.encode()
                path.write_bytes(data)
                pages[path] = [text]
                rows.append({'document': f'doc{i}', 'procedure': f'proc{i}',
                             'sha256': hashlib.sha256(data).hexdigest(), 'local_path': str(path),
                             'source_url': f'https://example.org/{i}', 'language': 'en',
                             'rights': 'public_research', 'review_status': 'unreviewed',
                             'evidence_pages': [1]})
            rows[2]['procedure'] = None
            rows[3]['rights'] = 'unknown'
            dev = [{'id': 'd', 'procedure': 'PROC1', 'document': 'old', 'text': 'different'}]
            result = audit(rows, dev, root, pages.__getitem__)
            by_doc = {r['document']: r for r in result['documents']}
            self.assertEqual(by_doc['doc0']['group'], by_doc['doc4']['group'])
            self.assertEqual(by_doc['doc1']['proposal'], 'quarantine')
            self.assertIn('development_provenance', by_doc['doc1']['record_reasons'])
            self.assertEqual(by_doc['doc2']['proposal'], 'quarantine')
            self.assertEqual(by_doc['doc3']['proposal'], 'quarantine')
            self.assertTrue(all(not r['training_approved'] for r in result['documents']))
            again = audit(list(reversed(rows)), dev, root, pages.__getitem__)
            self.assertEqual({r['document']: r['proposal'] for r in again['documents']},
                             {r['document']: r['proposal'] for r in result['documents']})
            historical = [{'metadata': {'procedure': 'proc0'},
                           'messages': [{'role': 'user', 'content': texts[1]}]}]
            screened = {r['document']: r for r in
                        audit(rows, dev, root, pages.__getitem__, historical=historical)['documents']}
            self.assertIn('historical_procedure', screened['doc0']['record_reasons'])
            self.assertIn('historical_text_overlap', screened['doc1']['record_reasons'])
            legacy = {r['document']: r for r in audit(
                rows, [], root, pages.__getitem__, source_hashes={'old': rows[0]['sha256']})['documents']}
            self.assertIn('legacy_source_exposure', legacy['doc0']['record_reasons'])
            self.assertIsNone(legacy['doc0']['tentative_partition'])

    def test_hash_and_page_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / 'file.pdf'
            p.write_bytes(b'pdf')
            row = {'document': 'd', 'procedure': 'p', 'sha256': 'bad', 'local_path': str(p),
                   'source_url': 'https://example.org', 'language': 'en', 'rights': 'public_research',
                   'review_status': 'unreviewed', 'evidence_pages': [0]}
            result = audit([row], [], root, lambda _: ['text'])
            self.assertIn('missing_or_mismatched_pdf', result['documents'][0]['record_reasons'])
            row['sha256'] = hashlib.sha256(b'pdf').hexdigest()
            result = audit([row], [], root, lambda _: ['text'])
            self.assertIn('invalid_page', result['documents'][0]['record_reasons'])

    def test_shingles_keep_numbers(self):
        a = 'one two three four five six seven eight nine ten eleven twelve'
        self.assertTrue(similar(shingles(a), shingles(a)))
        self.assertFalse(similar(shingles(a), shingles('short')))
