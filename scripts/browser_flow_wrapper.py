import sys,os,runpy,functools
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import database.store as store
initialize,connect=store.initialize,store.connect
db=Path(os.environ['TENDERAI_TEST_DB'])
store.initialize=lambda:initialize(db)
store.seed=lambda c:None
import core.retrieval.search as search
search.ROOT=db.parent
search.connect=lambda:connect(db)
search.MODEL=os.environ['TENDERAI_EMBED_PATH']
import sentence_transformers
sentence_transformers.SentenceTransformer=functools.partial(sentence_transformers.SentenceTransformer,device='cpu')
runpy.run_path(str(root/'app/main.py'),run_name='__main__')

