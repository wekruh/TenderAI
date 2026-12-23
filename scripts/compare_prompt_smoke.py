"""Compare the default and experimental advanced prompts on one public example.

Requires the local bootstrap and model dependencies. This is a smoke test,
not a held-out evaluation.
"""
import json,time
import pathlib,sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from core.retrieval.search import Search
from core.models.local_model import LocalModel
from core.generation.answer import generate_answer, document_names
q='What is the minimum annual turnover required?'
print('Searching',flush=True)
hits=Search().search(q,procedure_ids=['EUROHPC/2026/OP/0004'],rerank=True)
print('Pages',[(document_names().get(h['document_id'],h['document_id'][:12]),h['page']) for h in hits],flush=True)
assert hits
model=LocalModel(adapter=None).load()
results=[]
for prompt in ['advanced','advanced_v2']:
 start=time.time()
 r=generate_answer(model,q,hits[:5],prompt,max_new_tokens=180)
 row={k:r[k] for k in ['answer','citations','valid_citations','unsupported','insufficient','json_valid']}
 row.update(prompt=prompt,seconds=round(time.time()-start,2))
 results.append(row)
 print(json.dumps(row,ensure_ascii=False),flush=True)
print('DONE',flush=True)
