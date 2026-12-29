"""Offline Streamlit and loader smoke tests for the V3 MPS selection."""
import json
import pathlib
import sys
import tempfile
import types
import unittest
from unittest.mock import MagicMock, patch

from core.models import local_model

try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    AppTest = None


def fake_torch(mps=False, cuda=False):
    return types.SimpleNamespace(
        cuda=types.SimpleNamespace(is_available=lambda: cuda),
        backends=types.SimpleNamespace(mps=types.SimpleNamespace(is_available=lambda: mps)),
        float16='float16', float32='float32')


class DeviceTests(unittest.TestCase):
    def test_explicit_devices_are_checked(self):
        self.assertEqual(local_model.resolve_device(None, fake_torch()), 'cpu')
        self.assertEqual(local_model.resolve_device('auto', fake_torch(cuda=True)), 'cuda')
        self.assertEqual(local_model.resolve_device('mps', fake_torch(mps=True)), 'mps')
        for device in ('mps', 'cuda', 'unknown'):
            with self.subTest(device=device), self.assertRaises(ValueError):
                local_model.resolve_device(device, fake_torch())

    def test_loader_moves_pinned_model_to_mps_in_float32(self):
        tokenizer = MagicMock()
        causal = MagicMock()
        weights = causal.from_pretrained.return_value
        weights.to.return_value = weights
        peft = MagicMock()
        adapted = peft.PeftModel.from_pretrained.return_value
        transformers = types.SimpleNamespace(AutoTokenizer=tokenizer, AutoModelForCausalLM=causal)
        with patch.dict(sys.modules, {'torch': fake_torch(mps=True), 'transformers': transformers, 'peft': peft}), \
             patch.object(local_model, 'adapter_base_path', return_value='/pinned/snapshot'):
            model = local_model.LocalModel('base', '/adapter', device='mps').load()
        causal.from_pretrained.assert_called_once_with('/pinned/snapshot', torch_dtype='float32')
        tokenizer.from_pretrained.assert_called_once_with('/pinned/snapshot')
        weights.to.assert_called_once_with('mps')
        self.assertIs(model.model, adapted)
        self.assertTrue(model.has_adapter)
        self.assertEqual(model.device, 'mps')


@unittest.skipIf(AppTest is None, 'Streamlit is unavailable')
class ExtractionAppTest(unittest.TestCase):
    def test_demo_hides_company_facts_but_preserves_source_warnings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder)
            (path / 'adapter_config.json').write_text('{}')
            (path / 'adapter_model.safetensors').touch()
            for details in ('0', '1'):
                with self.subTest(details=details), patch.dict('os.environ', {
                    'TENDERAI_DEMO_STATE': folder, 'TENDERAI_ADDITIONAL_TOOLS': details,
                    'TENDERAI_DEMO_NF4': '0',
                }), patch('app.extraction_page.DEFAULT_ADAPTER', folder), \
                     patch('app.extraction_page._extractor') as extractor:
                    extractor.return_value.has_adapter = False
                    parsed = {'type': 'financial_turnover', 'scope': 'company', 'mandatory': 'mandatory',
                              'expression': {'field': 'turnover_average', 'op': 'gt', 'value': 12000000,
                                             'currency': 'EUR', 'window_years': 2}}
                    extractor.return_value.extract.return_value = {
                        'model': 'fine-tuned', 'parsed': parsed, 'raw': json.dumps(parsed), 'errors': []}
                    app = AppTest.from_string('import streamlit as st\nfrom app.extraction_page import render\nrender(st)').run()
                    app.text_area[0].set_value('Average annual turnover of at least EUR 12,000,000 over the past two years.').run()
                    app.button[0].click().run()
                    self.assertFalse(app.exception)
                    self.assertTrue(app.warning)
                    self.assertEqual(any('Company facts' in x.value for x in app.subheader), details == '1')
                    self.assertEqual(any('Average annual turnover' in x.label for x in app.text_input), details == '1')

    def test_qualified_fact_labels_preserve_keys_and_currency(self):
        from app.extraction_page import _fact_label
        from core.extraction.model_extractor import required_facts
        for condition, label in [
            (dict(field='turnover_average', window_years=2, currency='EUR'), 'Average annual turnover, 2 years (EUR)'),
            (dict(field='language_level', role='team_lead', language='English'), 'Language level, role: team lead, language: English'),
            (dict(field='similar_projects', window_years=1), 'Number of similar projects, 1 year'),
            (dict(field='gdpr_compliance'), 'GDPR compliance'),
        ]:
            fact, = required_facts(condition)
            original = fact.copy()
            self.assertEqual(_fact_label(fact), label)
            self.assertEqual(fact, original)

    @patch.dict('os.environ', {'TENDERAI_ADDITIONAL_TOOLS': '1'})
    def test_saved_extraction_layout_without_loading_weights(self):
        app = AppTest.from_string("""
import json
from pathlib import Path
import streamlit as st
from app.extraction_page import render_runs
from finetune.schema import validate_target
data = Path('data/finetune/test_real.jsonl').read_text(encoding='utf-8').splitlines()
row = next(json.loads(line) for line in data if json.loads(line)['metadata']['id'] == 'ec_f1')
raw = row['messages'][-1]['content']
parsed = json.loads(raw)
runs = [dict(model=name, parsed=parsed, raw=raw, errors=validate_target(parsed), seconds=None)
        for name in ('F · experimental', 'base')]
render_runs(st, runs)
""").run()
        self.assertFalse(app.exception)
        self.assertEqual([x.value for x in app.subheader], ['Base model', 'Fine-tuned (two-step)'])
        self.assertEqual([x.label for x in app.expander], ['Details · raw JSON'] * 2)
        self.assertEqual(len(app.get('html')), 2)
        for x in app.get('html'):
            self.assertIn('<th>Field</th><th>Value</th>', x.proto.body)
            self.assertIn('average annual turnover', x.proto.body)
        self.assertEqual(sum(x.value.startswith('Format valid:') for x in app.caption), 1)
        self.assertEqual(len(app.json), 2)

    def test_v3_mps_selection_reaches_extractor_without_loading_weights(self):
        class FakeModel:
            has_adapter = True

            def __init__(self):
                self.calls = []

            def load(self):
                return self

            def chat(self, messages, adapter=False, max_new_tokens=320):
                self.calls.append((messages, adapter, max_new_tokens))
                return json.dumps({'type': 'other', 'scope': 'unknown',
                                   'mandatory': 'unclear', 'expression': None})

            def label(self, adapter):
                return 'fine-tuned' if adapter else 'base'

        fake = FakeModel()
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder)
            (path / 'adapter_config.json').write_text('{}')
            (path / 'adapter_model.safetensors').touch()
            with patch('app.extraction_page.V3_ADAPTER', folder), \
                 patch('app.model_cache.get_model', return_value=fake) as get_model:
                app = AppTest.from_string(
                    'import streamlit as st\nfrom app.extraction_page import render\nrender(st)',
                    default_timeout=20).run()
                next(x for x in app.selectbox if x.label == 'Extraction model').select('Colab V3').run()
                next(x for x in app.selectbox if x.label == 'Model device').select('MPS').run()
                app.text_area[0].set_value('The tenderer must have ISO 27001 certification.').run()
                app.button[0].click().run()
                self.assertFalse(app.exception)
                self.assertFalse(app.error)
                get_model.assert_called_once_with(local_model.V3_BASE, folder, 'mps')
                self.assertEqual([call[1] for call in fake.calls], [True, False])
                from finetune.schema import SYSTEM_PROMPT
                self.assertEqual(fake.calls[0][0][0]['content'], SYSTEM_PROMPT)
                self.assertIn('ISO 27001', fake.calls[0][0][1]['content'])


if __name__ == '__main__':
    unittest.main()
