import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

if not all(importlib.util.find_spec(name) for name in ('streamlit',)):
    raise unittest.SkipTest('Optional packages are not installed: streamlit')

from app import answer_panel, model_cache
from core.models import local_model
from core.retrieval.search import Search


class DemoModelTests(unittest.TestCase):
    def test_demo_environment_selects_shared_nf4_adapter_model(self):
        with patch.dict(os.environ, {'TENDERAI_DEMO_NF4': '1'}), \
             patch.object(model_cache, 'get_model', return_value=object()) as get_model:
            self.assertTrue(model_cache.demo_nf4())
            model_cache.get_answer_model()
        self.assertEqual(get_model.call_args.args,
                         (local_model.DEFAULT_BASE, local_model.DEFAULT_ADAPTER or None, 'cuda', True))

    def test_default_answer_model_stays_base_without_adapter(self):
        with patch.dict(os.environ, {}, clear=True), \
             patch.object(model_cache, 'get_model', return_value=object()) as get_model:
            model_cache.get_answer_model()
        self.assertEqual(get_model.call_args.args, (local_model.DEFAULT_BASE, None))
        self.assertFalse(model_cache.demo_nf4())

    def test_extraction_uses_the_same_cache_arguments_in_demo_mode(self):
        from app.extraction_page import _extractor
        fake_model = object()
        with patch.dict(os.environ, {'TENDERAI_DEMO_NF4': '1'}), \
             patch.object(model_cache, 'get_model', return_value=fake_model) as cached:
            model_cache.get_answer_model()
            _extractor(None, local_model.DEFAULT_BASE, local_model.DEFAULT_ADAPTER or None, 'cuda', True)
        expected = (local_model.DEFAULT_BASE, local_model.DEFAULT_ADAPTER or None, 'cuda', True)
        self.assertEqual(cached.call_args_list[0].args, expected)
        self.assertEqual(cached.call_args_list[1].args, expected)


class FakeStreamlit:
    def __init__(self, checkbox_values=None):
        self.checkbox_values = checkbox_values or {}
        self.checkbox_defaults = {}
        self.captions = []

    def expander(self, label):
        from contextlib import nullcontext
        return nullcontext()

    def checkbox(self, label, value=False, **kwargs):
        self.checkbox_defaults[label] = value
        return self.checkbox_values.get(label, value)

    def radio(self, label, options, **kwargs):
        return options[0]

    def button(self, label, **kwargs):
        return True

    def caption(self, value):
        self.captions.append(value)


class DirectGeneratorTests(unittest.TestCase):
    def _run_panel(self, env, selected_direct):
        from app import answer_panel
        st = FakeStreamlit({'Generate an answer from these sources': True,
                            'Use the generative model directly': selected_direct})
        result = {'answer': 'answer'}
        with patch.dict(os.environ, env, clear=True), \
             patch('app.live_scoped_qa.live_answer', return_value={'rule': True}) as live, \
             patch('app.live_scoped_qa.display_result', return_value=result), \
             patch.object(answer_panel, '_generate', return_value=result) as generate, \
             patch.object(answer_panel, '_render_result'):
            answer_panel.render_answer(st, 'question', [{'document_id': 'd', 'page': 1, 'procedure_id': 'P1'}], conn=object())
        return st, live, generate

    def test_direct_option_skips_scoped_answer_and_generates(self):
        st, live, generate = self._run_panel({}, True)
        live.assert_not_called()
        generate.assert_called_once()
        self.assertFalse(st.checkbox_defaults['Generate short answer'])
        self.assertIn('Use the generative model directly', st.checkbox_defaults)
        self.assertTrue(any('generative model' in caption for caption in st.captions))

    def test_scoped_only_hides_direct_option_and_keeps_rule_path(self):
        st, live, generate = self._run_panel({'TENDERAI_SCOPED_ONLY': '1'}, False)
        live.assert_called_once()
        generate.assert_not_called()
        self.assertNotIn('Use the generative model directly', st.checkbox_defaults)
        self.assertNotIn('Generate short answer', st.checkbox_defaults)
        self.assertTrue(any('rule-based inference' in caption for caption in st.captions))

    def test_short_answer_demo_default_and_opt_out(self):
        quote = 'The tenderer must have a minimum yearly turnover of EUR 750,000.'
        summary = 'The minimum annual turnover is EUR 750,000.'
        hit = dict(document_id='d', page=1, context=quote)
        for enabled, reply in [(True, summary), (False, summary), (True, 'Invented EUR 23.')]:
            with self.subTest(enabled=enabled, reply=reply):
                st = MagicMock()
                options = FakeStreamlit({'Generate an answer from these sources': True,
                                         'Generate short answer': enabled})
                st.checkbox.side_effect = options.checkbox
                st.radio.side_effect = options.radio
                model = SimpleNamespace(chat=MagicMock(side_effect=['A', reply]))
                with patch.dict(os.environ, {'TENDERAI_DEMO_NF4': '1'}, clear=True), \
                     patch.object(model_cache, 'get_answer_model', return_value=model):
                    answer_panel.render_answer(st, 'What minimum annual turnover is required?', [hit])
                self.assertTrue(options.checkbox_defaults['Generate short answer'])
                self.assertEqual(model.chat.call_count, 2 if enabled else 1)
                headings = [call.args[0] for call in st.subheader.call_args_list]
                self.assertEqual(headings, ['Answer'])
                labels = [call.args[0] for call in st.caption.call_args_list]
                self.assertIn('Source quotation', labels)
                st.html.assert_called_once()
                self.assertEqual(st.html.call_args.args[0].split('>', 1)[1], quote + '</blockquote>')
                st.warning.assert_called()
                if enabled and reply == summary:
                    self.assertLess(labels.index('Short answer (generative model)'), labels.index('Source quotation'))
                    st.text.assert_any_call(summary)
                else:
                    self.assertNotIn('Short answer (generative model)', labels)
                    self.assertNotIn(reply, str(st.mock_calls))
                    if enabled:
                        st.caption.assert_any_call('The short answer could not be verified against the source and was not shown.')

    def test_snapshot_label_requires_matching_qwen_3b_config(self):
        from app import answer_panel
        with self.subTest('matching config'), __import__('tempfile').TemporaryDirectory() as folder:
            root = Path(folder) / ('a' * 40)
            root.mkdir()
            (root / 'config.json').write_text(json.dumps({'model_type': 'qwen2', 'hidden_size': 2048,
                                                          'num_hidden_layers': 36}), encoding='utf-8')
            (root / 'tokenizer_config.json').write_text(json.dumps({'chat_template': '<|im_start|>'}), encoding='utf-8')
            with patch.object(answer_panel, 'DEFAULT_BASE', str(root)):
                self.assertIn('Qwen2.5-3B-Instruct', answer_panel._answer_source_label(True))
            (root / 'config.json').write_text(json.dumps({'model_type': 'qwen2', 'hidden_size': 1024,
                                                          'num_hidden_layers': 24}), encoding='utf-8')
            with patch.object(answer_panel, 'DEFAULT_BASE', str(root)):
                self.assertIn(root.name, answer_panel._answer_source_label(True))


class FakeDB:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql, params=()):
        if sql.startswith('select c.*,d.procedure_id'):
            return SimpleNamespace(fetchall=lambda: self.rows)
        if sql.startswith('select text from pages'):
            row = next((r for r in self.rows if r['document_id'] == params[0] and r['page'] == params[1]), None)
            return SimpleNamespace(fetchone=lambda: {'text': row['text']} if row else None)
        raise AssertionError(sql)


class FakeCollection:
    def __init__(self, ids):
        self.ids = ids

    def count(self):
        return len(self.ids)

    def query(self, **kwargs):
        return {'ids': [self.ids]}


class RerankSnapshotTests(unittest.TestCase):
    def test_pre_rerank_and_final_ranking_are_both_exposed(self):
        rows = [
            {'id': 'a', 'document_id': 'doc-a', 'page': 1, 'parent_id': 'pa', 'text': 'A',
             'procedure_id': 'P1', 'lot_id': None, 'version': None},
            {'id': 'b', 'document_id': 'doc-b', 'page': 2, 'parent_id': 'pb', 'text': 'B',
             'procedure_id': 'P1', 'lot_id': None, 'version': None},
            {'id': 'c', 'document_id': 'doc-c', 'page': 3, 'parent_id': 'pc', 'text': 'C',
             'procedure_id': 'P1', 'lot_id': None, 'version': None},
        ]
        search = Search.__new__(Search)
        search.db = FakeDB(rows)
        search.col = FakeCollection(['a', 'b', 'c'])
        search.embed = SimpleNamespace(encode=lambda *args, **kwargs: [[1]])
        search._cross = SimpleNamespace(max_length=256, predict=lambda pairs, **kwargs: [0.1, 0.9, 0.5])
        hits = search.search('query', k=2, hybrid=False, parent=True, rerank=True)
        self.assertEqual([(row['document_id'], row['page']) for row in hits.pre_rerank],
                         [('doc-a', 1), ('doc-b', 2)])
        self.assertEqual([(row['document_id'], row['page']) for row in hits],
                         [('doc-b', 2), ('doc-c', 3)])
        self.assertEqual(search.search('query', k=2, hybrid=False, parent=True, rerank=False).pre_rerank, None)

    def test_comparison_rows_show_rank_change_side_by_side(self):
        from app.flow_ui import rerank_comparison_rows
        before = [{'document_id': 'a', 'page': 1, 'retrieval_score': 0.2},
                  {'document_id': 'b', 'page': 2, 'retrieval_score': 0.1}]
        after = [{'document_id': 'b', 'page': 2, 'retrieval_score': 0.1, 'rerank_score': 0.9},
                 {'document_id': 'a', 'page': 1, 'retrieval_score': 0.2, 'rerank_score': 0.4}]
        rows = rerank_comparison_rows(before, after, {'a': 'Document A', 'b': 'Document B'})
        self.assertEqual(rows[0]['Before reranking \u00b7 document'], 'Document A')
        self.assertEqual(rows[0]['After reranking \u00b7 document'], 'Document B')
        self.assertEqual(rows[0]['Rank change'], '+1')
        self.assertEqual(rows[1]['Rank change'], '-1')


class DemoScriptTests(unittest.TestCase):
    def test_script_has_both_modes_and_parses_in_windows_powershell(self):
        script = Path(__file__).resolve().parents[1] / 'scripts' / 'start_demo.ps1'
        raw = script.read_bytes()
        self.assertTrue(raw.startswith(b'\xef\xbb\xbf'))
        text = raw.decode('utf-8-sig')
        for setting in ('[switch]$Cpu', 'CUDA_VISIBLE_DEVICES', 'TENDERAI_SCOPED_ONLY',
                        r'TenderAI-final-rehearsal\demo-state-9docs',
                        'TENDERAI_DEMO_NF4', 'HF_HUB_CACHE', 'TVM_FFI_DISABLE_TORCH_C_DLPACK',
                        'models--cross-encoder--ms-marco-MiniLM-L-6-v2', 'torch.cuda.is_available()'):
            self.assertIn(setting, text)
        powershell = shutil.which('powershell.exe') or shutil.which('powershell')
        if not powershell:
            self.skipTest('Windows PowerShell is unavailable')
        result = subprocess.run([powershell, '-NoProfile', '-Command',
                                 f"[scriptblock]::Create((Get-Content -Raw -LiteralPath '{script}')) | Out-Null"],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == '__main__':
    unittest.main()
