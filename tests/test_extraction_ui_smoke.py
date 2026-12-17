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
                app.selectbox[0].select('Colab V3').run()
                app.selectbox[1].select('MPS').run()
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
