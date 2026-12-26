import importlib.util
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch

from core.models import local_model


class AdapterSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.adapter = self.root / 'tenderai-v3'
        self.adapter.mkdir()
        self.config = self.adapter / 'adapter_config.json'
        self.config.write_text(json.dumps({'base_model_name_or_path': local_model.V3_BASE,
                                           'revision': local_model.V3_REVISION}))
        (self.adapter / 'adapter_model.safetensors').touch()
        self.v3 = patch.object(local_model, 'V3_ADAPTER', str(self.adapter))
        self.v3.start()
        self.addCleanup(self.v3.stop)

    @unittest.skipUnless(importlib.util.find_spec('huggingface_hub'), 'huggingface_hub is not installed')
    def test_v3_uses_only_pinned_local_snapshot(self):
        with patch('huggingface_hub.snapshot_download', return_value='/cache/pinned') as download:
            self.assertEqual(local_model.adapter_base_path(local_model.V3_BASE, self.adapter), '/cache/pinned')
        download.assert_called_once_with(repo_id=local_model.V3_BASE,
                                         revision=local_model.V3_REVISION, local_files_only=True)

    def test_missing_weights_or_config_never_fall_back(self):
        (self.adapter / 'adapter_model.safetensors').unlink()
        with self.assertRaises(FileNotFoundError):
            local_model.LocalModel(adapter=str(self.adapter)).load()
        self.config.unlink()
        with self.assertRaises(FileNotFoundError):
            local_model.adapter_base_path(local_model.V3_BASE, self.adapter)

    def test_v3_rejects_wrong_revision_or_base(self):
        with self.assertRaises(ValueError):
            local_model.adapter_base_path('another/model', self.adapter)
        self.config.write_text(json.dumps({'base_model_name_or_path': local_model.V3_BASE,
                                           'revision': None}))
        with self.assertRaises(ValueError):
            local_model.adapter_base_path(local_model.V3_BASE, self.adapter)

    def test_local_snapshot_must_match_revision(self):
        snapshot = self.root / local_model.V3_REVISION
        snapshot.mkdir()
        self.assertEqual(local_model.adapter_base_path(str(snapshot), self.adapter), str(snapshot))
        with self.assertRaises(ValueError):
            local_model.adapter_base_path(str(self.root), self.adapter)

    def test_base_only_is_explicit_and_legacy_adapter_remains_supported(self):
        self.assertEqual(local_model.adapter_base_path('base', None), 'base')
        model = local_model.LocalModel(adapter=None)
        model.model = object()
        with self.assertRaisesRegex(RuntimeError, 'adapter was requested'):
            model.chat([], adapter=True)
        self.config.write_text(json.dumps({'base_model_name_or_path': local_model.V3_BASE, 'revision': None}))
        with patch.object(local_model, 'V3_ADAPTER', str(self.root / 'other')):
            self.assertEqual(local_model.adapter_base_path('custom/base', self.adapter), 'custom/base')

    @unittest.skipUnless(importlib.util.find_spec('huggingface_hub'), 'huggingface_hub is not installed')
    def test_local_snapshot_missing_is_reported(self):
        with patch('huggingface_hub.snapshot_download', side_effect=FileNotFoundError('missing')):
            with self.assertRaisesRegex(FileNotFoundError, 'local cache'):
                local_model.adapter_base_path(local_model.V3_BASE, self.adapter)


class ExtractionPresetTests(unittest.TestCase):
    class UI:
        def __init__(self, preset):
            self.preset = preset
            self.session_state = {}
            self.messages = []
            self.disabled = None
            self.base = None

        def expander(self, *args):
            from contextlib import nullcontext
            return nullcontext()

        def selectbox(self, label, options, **kwargs):
            return self.preset if label == 'Extraction model' else options[0]

        def text_input(self, label, value, **kwargs):
            if label == 'Base model':
                self.base = value
            return value

        def checkbox(self, *args, **kwargs):
            return True

        def caption(self, text):
            self.messages.append(text)

        def error(self, text):
            self.messages.append(text)

        def text_area(self, label, value, **kwargs):
            return value

        def button(self, label, disabled=False, *, type):
            self.disabled = disabled
            return False

    @unittest.skipUnless(importlib.util.find_spec('streamlit'), 'streamlit is not installed')
    @patch.dict('os.environ', {'TENDERAI_ADDITIONAL_TOOLS': '1'})
    def test_missing_v3_is_disabled_and_base_only_is_available(self):
        from app import extraction_page
        with tempfile.TemporaryDirectory() as temp, patch.object(extraction_page, 'V3_ADAPTER', temp):
            ui = self.UI('Colab V3')
            extraction_page.render(ui)
            self.assertTrue(ui.disabled)
            self.assertEqual(ui.base, local_model.V3_BASE)
            ui = self.UI('Base model only')
            extraction_page.render(ui)
            self.assertFalse(ui.disabled)


if __name__ == '__main__':
    unittest.main()
