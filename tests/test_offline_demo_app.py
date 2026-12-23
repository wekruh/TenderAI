"""Keep the runpy offline launcher patches stable across Streamlit reruns."""
import importlib.util
import inspect
import os
import pathlib
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]


class OfflineDemoPatchTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('sentence_transformers'), 'sentence_transformers is not installed')
    def test_launcher_patches_once_and_preserves_initialize_signature(self):
        import database.store as store
        import core.retrieval.search as search
        import sentence_transformers

        original = {
            "connect": store.connect,
            "initialize": store.initialize,
            "seed": store.seed,
            "search_root": search.ROOT,
            "search_connect": search.connect,
            "search_model": search.MODEL,
            "sentence": sentence_transformers.SentenceTransformer,
            "cross": sentence_transformers.CrossEncoder,
            "guard": getattr(store, "_offline_demo_patched", None),
        }
        signature = inspect.signature(store.initialize)
        runner = runpy.run_path
        try:
            with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, {
                "TENDERAI_DEMO_STATE": temporary,
                "TENDERAI_EMBED_PATH": "unused-no-model",
            }), patch.object(runpy, "run_path", return_value={}):
                runner(str(ROOT / "scripts/offline_demo_app.py"))
                initialize_wrapper = store.initialize
                connect_wrapper = store.connect
                sentence_wrapper = sentence_transformers.SentenceTransformer
                cross_wrapper = sentence_transformers.CrossEncoder
                self.assertEqual(inspect.signature(initialize_wrapper), signature)
                runner(str(ROOT / "scripts/offline_demo_app.py"))
                self.assertIs(store.initialize, initialize_wrapper)
                self.assertIs(store.connect, connect_wrapper)
                self.assertIs(sentence_transformers.SentenceTransformer, sentence_wrapper)
                self.assertIs(sentence_transformers.CrossEncoder, cross_wrapper)
        finally:
            store.connect = original["connect"]
            store.initialize = original["initialize"]
            store.seed = original["seed"]
            search.ROOT = original["search_root"]
            search.connect = original["search_connect"]
            search.MODEL = original["search_model"]
            sentence_transformers.SentenceTransformer = original["sentence"]
            sentence_transformers.CrossEncoder = original["cross"]
            if original["guard"] is None:
                delattr(store, "_offline_demo_patched")
            else:
                store._offline_demo_patched = original["guard"]


if __name__ == "__main__":
    unittest.main()
