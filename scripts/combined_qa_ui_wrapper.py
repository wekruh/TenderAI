"""Run the app against an isolated, pre-indexed copy for the Chrome smoke test."""
import functools
import json
import os
from pathlib import Path
import runpy
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import database.store as store

initialize, connect = store.initialize, store.connect
db = Path(os.environ['TENDERAI_TEST_DB'])
store.initialize = lambda: initialize(db)
store.seed = lambda conn: None

import core.retrieval.search as search
search.ROOT = db.parent
search.connect = lambda: connect(db)
search.MODEL = os.environ['TENDERAI_EMBED_PATH']
import sentence_transformers
sentence_transformers.SentenceTransformer = functools.partial(
    sentence_transformers.SentenceTransformer, device='cpu')

from core.generation import answer
names = json.loads(Path(os.environ['TENDERAI_UI_NAMES']).read_text(encoding='utf8'))
answer.document_names = lambda: names
runpy.run_path(str(root / 'app/main.py'), run_name='__main__')
