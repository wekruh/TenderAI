import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.assemble_v10_sources import ROOT, assemble, external, fetch


class SourceAssemblyTests(unittest.TestCase):
    def test_repository_is_not_a_data_directory(self):
        with self.assertRaises(ValueError):
            external(ROOT / 'local-data')

    def test_fetch_rejects_untrusted_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalog = {'sources': {'x': {'source_url': 'https://example.org/a.pdf', 'sha256': '0' * 64}}}
            with self.assertRaises(ValueError):
                fetch(tmp, catalog)

    def test_assemble_pins_source_and_preserves_unreviewed_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            content = b'%PDF-test'
            digest = hashlib.sha256(content).hexdigest()
            (root / (digest + '.pdf')).write_bytes(content)
            seed = dict(source_key='x', id='one', question='A question?', answer='An answer.',
                        evidence_quote='An answer.', page=1, answerable=True, split='train')
            (root / 'seeds.jsonl').write_text(json.dumps(seed), encoding='utf8')
            source = dict(document='doc', procedure='procedure', sha256=digest,
                          source_url='https://www.euspa.europa.eu/sites/default/files/a.pdf',
                          license='credit', permission='permitted')
            catalog = dict(sources={'x': source}, excluded_procedures=['other'], scope='test',
                           permission_notice='notice')
            with patch('finetune.qa_v10_data.prepare', return_value=([1], [2])) as validate:
                assemble(root / 'seeds.jsonl', root, root / 'output', catalog)
            validate.assert_called_once()
            row = json.loads((root / 'output/train.jsonl').read_text(encoding='utf8'))
            self.assertEqual(row['review_status'], 'unreviewed')
            self.assertEqual(row['sha256'], digest)
            with self.assertRaises(ValueError):
                assemble(root / 'seeds.jsonl', root, root / 'output', catalog)


if __name__ == '__main__':
    unittest.main()
