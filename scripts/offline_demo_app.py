"""Streamlit entry point for the isolated offline demo launcher."""
import functools
import os
import runpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import database.store as store
import core.retrieval.search as search
import sentence_transformers

state = Path(os.environ["TENDERAI_DEMO_STATE"])
if not getattr(store, "_offline_demo_patched", False):
    connect, initialize = store.connect, store.initialize

    def _offline_connect(path=state / "data/processed/tenderai.sqlite"):
        return connect(path)

    @functools.wraps(initialize)
    def _offline_initialize(path=store.DB):
        from database.demo_notices import seed_demo_notices
        connection = initialize(state / "data/processed/tenderai.sqlite")
        with connection:
            seed_demo_notices(connection)
        return connection

    store.connect = _offline_connect
    store.initialize = _offline_initialize
    store.seed = lambda connection: None
    store._offline_demo_patched = True
    search.ROOT = state
    search.connect = store.connect
    search.MODEL = os.environ["TENDERAI_EMBED_PATH"]
    sentence_transformers.SentenceTransformer = functools.partial(
        sentence_transformers.SentenceTransformer, device="cpu"
    )
    sentence_transformers.CrossEncoder = functools.partial(
        sentence_transformers.CrossEncoder, device="cpu"
    )
runpy.run_path(str(root / "app/main.py"), run_name="__main__")
