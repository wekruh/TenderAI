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
connect, initialize = store.connect, store.initialize
store.connect = lambda path=state / "data/processed/tenderai.sqlite": connect(path)
store.initialize = lambda: initialize(state / "data/processed/tenderai.sqlite")
store.seed = lambda connection: None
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
