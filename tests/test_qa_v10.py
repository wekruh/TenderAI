import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from core.generation.experimental_verify import generate_b
from finetune.qa_v10_data import SYSTEM, digest, prepare
from finetune.qa_v10_inference import AdapterView
from scripts.run_v10_pilot import verify_smoke


class V10Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.text = 'The minimum turnover amount is EUR 100,000.'
        self.valid_text = 'The minimum turnover amount is EUR 200,000.'
        self.audit = {'sources': {}, 'excluded_procedures': ['held-out']}
        self.rows = {}
        for split, count in (('train', 100), ('valid', 2)):
            pdf = self.root / (split + '.pdf')
            pdf.write_bytes(split.encode())
            sha = digest(pdf)
            self.audit['sources'][sha] = dict(file=str(pdf), source_url='https://example.org/' + split,
                                               license='test-permission', permission='permitted')
            text = self.text if split == 'train' else self.valid_text
            self.rows[split] = [dict(id=f'{split}-{i}', question=f'What minimum turnover amount applies to {split} item {i}?',
                answer=text, evidence_quote=text, document=split, procedure=split,
                page=1, sha256=sha, source_url='https://example.org/' + split, license='test-permission',
                split=split, answerable=True, review_status='unreviewed') for i in range(count)]
        self.write()

    def write(self):
        for split, rows in self.rows.items():
            (self.root / (split + '.jsonl')).write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf8')
        (self.root / 'audit.json').write_text(json.dumps(self.audit), encoding='utf8')
        self.hashes = {n: digest(self.root / n) for n in ('train.jsonl', 'valid.jsonl', 'audit.json')}

    def prepare(self):
        return prepare(self.root, self.hashes, page_reader=lambda p: [self.text if p.stem == 'train' else self.valid_text])

    def test_valid_and_negative_targets(self):
        self.rows['train'][0].update(answerable=False, answer='', evidence_quote='')
        self.write()
        train, valid = self.prepare()
        self.assertEqual((len(train), len(valid)), (100, 2))
        self.assertEqual(json.loads(train[0]['messages'][-1]['content']), {'answer': '', 'excerpts': []})
        target = json.loads(train[1]['messages'][-1]['content'])
        self.assertEqual(target['excerpts'][0]['quote'], self.text)

    def test_prompt_matches_direct_inference(self):
        class Capture:
            def chat(self, messages, **kwargs):
                self.messages = messages
                return '{"answer":"","excerpts":[]}'
        model = Capture()
        generate_b(model, self.rows['train'][0]['question'],
                   [dict(document_id='hash', page=1, context=self.text)], names={'hash': 'train'})
        self.assertEqual(model.messages[0]['content'], SYSTEM)
        train, _ = self.prepare()
        self.assertEqual(model.messages[1]['content'], train[0]['messages'][1]['content'])

    def test_split_and_exclusion_fail_closed(self):
        self.rows['valid'][0]['procedure'] = 'train'
        self.write()
        with self.assertRaisesRegex(ValueError, 'shared procedure'):
            self.prepare()
        self.rows['valid'][0]['procedure'] = 'held-out'
        self.write()
        with self.assertRaisesRegex(ValueError, 'excluded'):
            self.prepare()

    def test_hash_quote_and_permission_fail_closed(self):
        self.hashes['train.jsonl'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            self.prepare()
        self.rows['train'][0]['evidence_quote'] = 'An invented source quotation.'
        self.write()
        with self.assertRaisesRegex(ValueError, 'quote absent'):
            self.prepare()
        self.rows['train'][0]['evidence_quote'] = self.text
        next(iter(self.audit['sources'].values()))['permission'] = 'unverified'
        self.write()
        with self.assertRaisesRegex(ValueError, 'permission'):
            self.prepare()

    def test_source_and_quote_leakage_fail_closed(self):
        self.rows['valid'][0]['sha256'] = self.rows['train'][0]['sha256']
        self.write()
        with self.assertRaisesRegex(ValueError, 'source document shared'):
            self.prepare()
        self.rows['valid'][0]['sha256'] = self.rows['valid'][1]['sha256']
        self.rows['valid'][0]['evidence_quote'] = self.text
        self.write()
        with self.assertRaisesRegex(ValueError, 'quotation shared'):
            self.prepare()

    def test_adapter_views_toggle_explicitly(self):
        class Model:
            def chat(self, messages, **kwargs):
                return kwargs['adapter']
        model = Model()
        self.assertFalse(AdapterView(model, False).chat([], adapter=True))
        self.assertTrue(AdapterView(model, True).chat([], adapter=False))

    def test_smoke_gate(self):
        folder = self.root / 'smoke'
        (folder / 'adapter').mkdir(parents=True)
        (folder / 'adapter/adapter_model.safetensors').write_bytes(b'test')
        spec = dict(mode='smoke', smoke_selection='longest-first', data_hashes=self.hashes,
                    code_sha256={'finetune/qa_v10_data.py': digest(Path(__file__).resolve().parents[1] / 'finetune/qa_v10_data.py')})
        info = dict(steps=2, nonzero_lora_b=True, train_loss=0.5, eval_loss=0.4,
                    adapter_sha256=digest(folder / 'adapter/adapter_model.safetensors'))
        (folder / 'spec.json').write_text(json.dumps(spec), encoding='utf8')
        (folder / 'run_info.json').write_text(json.dumps(info), encoding='utf8')
        verify_smoke(folder, self.hashes)
        info['nonzero_lora_b'] = False
        (folder / 'run_info.json').write_text(json.dumps(info), encoding='utf8')
        with self.assertRaisesRegex(ValueError, 'smoke'):
            verify_smoke(folder, self.hashes)
