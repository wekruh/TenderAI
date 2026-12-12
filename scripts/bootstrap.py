"""Rebuild local demo data from tracked TED sample and hash-checked public documents."""
import argparse,csv,hashlib,json,pathlib,shutil,ssl,subprocess,sys,tempfile,urllib.request,urllib.error,time
import certifi
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from database.store import initialize,seed
from core.ingestion.pipeline import ingest

def download(entry):
 path=ROOT/entry['path'];expected=entry['sha256']
 if path.exists():
  if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise RuntimeError(f'{path}: existing file differs; preserved. Review it manually.')
  print('Verified existing:',path.relative_to(ROOT),flush=True);return
 path.parent.mkdir(parents=True,exist_ok=True)
 request=urllib.request.Request(entry['url'],headers={'User-Agent':'TenderAI-academic/1.0'})
 for attempt in range(4):
  try:
   with urllib.request.urlopen(request,timeout=90,context=ssl.create_default_context(cafile=certifi.where())) as response:data=response.read(30*1024*1024+1)
   break
  except urllib.error.HTTPError as error:
   if error.code not in (429,500,502,503,504) or attempt==3:raise
   print(f'{path.name}: HTTP {error.code}, retrying',flush=True);time.sleep(2**attempt)
 if len(data)>30*1024*1024 or not data.startswith(b'%PDF-') or hashlib.sha256(data).hexdigest()!=expected:raise RuntimeError(f'{path.name}: download failed PDF/hash verification; no file saved')
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(data);tmp=pathlib.Path(f.name)
 tmp.replace(path);print('Downloaded:',path.relative_to(ROOT),flush=True)

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--with-draft-requirements',action='store_true',help='import labelled real fine-tuning excerpts as machine-extracted drafts');args=parser.parse_args()
 for entry in json.loads((ROOT/'docs/SOURCE_DOCUMENTS.json').read_text()):download(entry)
 dest=ROOT/'data/processed/notices.json';dest.parent.mkdir(parents=True,exist_ok=True)
 if not dest.exists():shutil.copyfile(ROOT/'data/samples/ted_notices.json',dest)
 else:print('Preserving existing notices.json')
 queue=ROOT/'data/annotations/review_queue.csv';queue.parent.mkdir(parents=True,exist_ok=True)
 if not queue.exists():
  subprocess.run([sys.executable,str(ROOT/'verification_phase2/code/candidates.py')],check=True,cwd=ROOT)
  candidates=json.loads((ROOT/'verification_phase2/data/requirement_candidates_unreviewed.json').read_text())
  with queue.open('w',encoding='utf8',newline='') as f:
   w=csv.DictWriter(f,fieldnames=['id','document','page','original_text','review_status','reviewer','notes']);w.writeheader()
   for x in candidates:w.writerow({**{k:x[k] for k in ('id','document','page','original_text')},'review_status':'unreviewed'})
 else:print('Preserving existing review queue')
 c=initialize();seed(c)
 for entry in json.loads((ROOT/'docs/SOURCE_DOCUMENTS.json').read_text()):
  path=ROOT/entry['path']
  if path.parent.name=='documents':  # all nine PDFs, including verification_phase2 (BUDG, EC, EFSA), so evaluation questions on them are retrievable
   _,n=ingest(c,path,entry['url']);print('Ingested:',path.name,n,'pages',flush=True)
 subprocess.run([sys.executable,str(ROOT/'scripts/link_sources.py')],check=True,cwd=ROOT)
 if args.with_draft_requirements:
  subprocess.run([sys.executable,str(ROOT/'scripts/import_draft_requirements.py')],check=True,cwd=ROOT)
 from core.retrieval.search import Search
 search=Search()
 for method in ('fixed','section'):print('Indexed',method,search.index(method),flush=True)
 print('Ready. Run: streamlit run app/main.py')
if __name__=='__main__':main()
