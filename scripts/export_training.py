"""Export only explicitly approved, procedure-linked annotations; fail closed on missing IDs."""
import json,sys,pathlib,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from database.store import connect
rows=connect().execute("select * from review_candidates where status='approved'").fetchall();groups={}; texts={}
for r in rows:
 try: data=json.loads(r['structured_json']);proc=data['procedure_id']
 except (ValueError,TypeError,KeyError):raise SystemExit(f"Approved {r['id']} needs structured JSON and procedure_id")
 normalized=' '.join(r['original_text'].lower().split());other=texts.setdefault(normalized,proc)
 if other!=proc:raise SystemExit('Duplicate source text across different procedures; audit before splitting')
 groups.setdefault(proc,[]).append({'messages':[{'role':'user','content':r['original_text']},{'role':'assistant','content':json.dumps(data,ensure_ascii=False)}],'metadata':{'origin':'real_document_human_reviewed','procedure_id':proc,'reviewer':r['reviewer'],'document':r['document'],'page':r['page']}})
if len(groups)<3:raise SystemExit(f'Need at least 3 independently reviewed procedures; found {len(groups)}')
ordered=sorted(groups,key=lambda p:hashlib.sha256(p.encode()).hexdigest());splits={'test':ordered[:1],'valid':ordered[1:2],'train':ordered[2:]};out=ROOT/'data/processed/training';out.mkdir(exist_ok=True)
for split,ids in splits.items():
 data=[x for id in ids for x in groups[id]];(out/f'{split}.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in data));print(split,len(data),'procedures',len(ids))
