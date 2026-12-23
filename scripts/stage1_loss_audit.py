import json, os, sqlite3, re, sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from core.generation.experimental_fallback import source_windows, _terms
p=Path(os.environ['LOCALAPPDATA'])
w=p/'TenderAI-stage1'
qs={q['id']:q for q in json.loads((p/'TenderAI-v10-holdout/questions.json').read_text(encoding='utf-8-sig'))}
refs={r['id']:r for r in json.loads((w/'references-verified.json').read_text(encoding='utf-8-sig'))}
rows=[json.loads(s) for s in (w/'results.jsonl').read_text(encoding='utf8').splitlines()]
db=sqlite3.connect((p/'TenderAI-v10-evaluation/holdout-state/data/processed/tenderai.sqlite').as_uri()+'?mode=ro',uri=True)
out=[]
for row in rows:
 q=qs[row['id']]; ref=refs[row['id']]; names={q['sha256']:q['document']}
 page=db.execute('select text from pages where document_id=? and page=?',(q['sha256'],ref['page'])).fetchone()[0]
 hit=dict(document_id=q['sha256'],page=ref['page'],text=page,context=page,procedure_id=q['procedure'])
 for mode,evidence in [('B',hit),('C',dict(hit,text=ref['quote'],context=ref['quote']))]:
  candidates=source_windows(q['question'],[evidence],names)
  query=_terms(q['question'])
  text=_terms(evidence['context'])
  if row[mode]['uncertainty']=='No sufficiently relevant source window.':
   out.append(dict(id=q['id'],mode=mode,query_terms=sorted(query),matched=sorted(query & text),candidate_count=len(candidates),context_ends_punctuation=bool(re.search(r'[.!?]\\s*$',evidence['context']))))
   assert not candidates
with (w/'offline-loss-audit.json').open('x',encoding='utf8') as f:json.dump(out,f,ensure_ascii=False,indent=2)
for x in out:print(x['id'],x['mode'],'matched',len(x['matched']),'of',len(x['query_terms']),'candidates',x['candidate_count'])
