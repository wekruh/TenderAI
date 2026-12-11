"""Local dense/BM25 retrieval with optional RRF, parent context and cross-encoder."""
import pathlib,sys,re
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import chromadb
from sentence_transformers import SentenceTransformer,CrossEncoder
from rank_bm25 import BM25Okapi
from database.store import connect
MODEL='sentence-transformers/all-MiniLM-L6-v2'; RERANK='cross-encoder/ms-marco-MiniLM-L-6-v2'
def tokens(s):return re.findall(r'\w+',s.lower())
class Search:
 def __init__(self):
  self.db=connect();self.client=chromadb.PersistentClient(path=str(ROOT/'data/processed/chroma'));self.embed=SentenceTransformer(MODEL);self.col=self.client.get_or_create_collection('tender_chunks',metadata={'hnsw:space':'cosine'})
 def index(self,strategy='fixed'):
  rows=self.db.execute('select * from chunks where strategy=?',(strategy,)).fetchall()
  for start in range(0,len(rows),64):
   batch=rows[start:start+64];texts=[r['text'] for r in batch]; vectors=self.embed.encode(texts,normalize_embeddings=True).tolist()
   self.col.upsert(ids=[r['id'] for r in batch],documents=texts,embeddings=vectors,metadatas=[{'document_id':r['document_id'],'page':r['page'],'strategy':strategy,'parent_id':r['parent_id']} for r in batch])
  return len(rows)
 def search(self,query,k=5,strategy='fixed',hybrid=True,parent=True,rerank=True,document_id=None):
  where={'$and':[{'strategy':{'$eq':strategy}},{'document_id':{'$eq':document_id}}]} if document_id else {'strategy':{'$eq':strategy}}
  dense=self.col.query(query_embeddings=self.embed.encode([query],normalize_embeddings=True).tolist(),n_results=min(30,self.col.count()),where=where)
  ids=dense['ids'][0];scores={id:1/(60+i+1) for i,id in enumerate(ids)}
  rows=self.db.execute('select * from chunks where strategy=?'+(' and document_id=?' if document_id else ''),(strategy,document_id) if document_id else (strategy,)).fetchall();lookup={r['id']:dict(r) for r in rows}
  if hybrid and rows:
   bm=BM25Okapi([tokens(r['text']) for r in rows]);s=bm.get_scores(tokens(query)); order=sorted(range(len(rows)),key=lambda i:s[i],reverse=True)[:30]
   for rank,i in enumerate(order):
    if s[i]>0:scores[rows[i]['id']]=scores.get(rows[i]['id'],0)+1/(61+rank)
  candidates=[lookup[id] for id in sorted(scores,key=scores.get,reverse=True)[:30] if id in lookup]
  for r in candidates:r['retrieval_score']=scores[r['id']]
  if rerank and candidates:
   if getattr(self,'_cross',None) is None:self._cross=CrossEncoder(RERANK)  # load once, not per query
   cross=self._cross;vals=cross.predict([(query,r['text']) for r in candidates]);
   for r,v in zip(candidates,vals):r['rerank_score']=float(v)
   candidates.sort(key=lambda r:r['rerank_score'],reverse=True)
  result=[];seen=set()
  for r in candidates:
   if parent and r['parent_id'] in seen:continue
   seen.add(r['parent_id'])
   if parent:r['context']=self.db.execute('select text from pages where document_id=? and page=?',(r['document_id'],r['page'])).fetchone()[0][:3500]
   else:r['context']=r['text']
   result.append(r)
   if len(result)>=k:break
  return result
if __name__=='__main__':
 import json
 s=Search();print('indexed',s.index());print(json.dumps(s.search('What is the minimum annual turnover?'),ensure_ascii=False,indent=2))
