import hashlib,pathlib,re,sys
from pypdf import PdfReader
from docx import Document
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from database.store import initialize,seed

def pages(path):
 if path.suffix.lower()=='.pdf':return [p.extract_text() or '' for p in PdfReader(path).pages]
 if path.suffix.lower()=='.docx':return ['\n'.join(p.text for p in Document(path).paragraphs)] # DOCX has no reliable page numbering
 raise ValueError('PDF or DOCX required')
def fixed(text,size=900,overlap=150):
 if not 0<=overlap<size:raise ValueError('overlap must be smaller than size')
 return [text[i:i+size] for i in range(0,len(text),size-overlap) if text[i:i+size].strip()]
def sections(text,size=900):
 # PDF text is often line-wrapped; paragraph grouping is conservative and page-bound.
 pars=[re.sub(r'\s+',' ',p).strip() for p in re.split(r'\n\s*\n',text) if p.strip()]
 result=[];cur=''
 for p in pars:
  if cur and len(cur)+len(p)>size:result.append(cur);cur=''
  if len(p)>size:
   if cur:result.append(cur);cur=''
   result.extend(fixed(p,size,0))
  else:cur=(cur+' '+p).strip()
 if cur:result.append(cur)
 return result

def ingest(c,path,source_url,procedure_id=None,lot_id=None,version=None):
 texts=pages(path);did=hashlib.sha256(path.read_bytes()).hexdigest(); c.execute('INSERT OR IGNORE INTO documents(id,procedure_id,lot_id,source_url,version,pages,verification_status) VALUES(?,?,?,?,?,?,?)',(did,procedure_id,lot_id,source_url,version,len(texts),'unreviewed'))
 for num,text in enumerate(texts,1):
  clean=text.replace('\x00','').strip();c.execute('INSERT OR REPLACE INTO pages VALUES(?,?,?)',(did,num,clean))
  for strategy,chunks in [('fixed',fixed(clean)),('section',sections(clean))]:
   for idx,part in enumerate(chunks):
    cid=hashlib.sha256(f'{did}:{num}:{strategy}:{idx}'.encode()).hexdigest();c.execute('INSERT OR REPLACE INTO chunks VALUES(?,?,?,?,?,?)',(cid,did,num,strategy,f'{did}:{num}',part))
 c.commit();return did,len(texts)
if __name__=='__main__':
 c=initialize();seed(c)
 for f in sorted((ROOT/'verification/documents').glob('*.pdf')):
  did,count=ingest(c,f,'local:'+str(f));print(f.name,count,did[:12])
 print('chunks',c.execute('select strategy,count(*) from chunks group by strategy').fetchall())
