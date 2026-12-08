"""High-recall, explicitly unreviewed excerpts; never consumed as ground truth."""
import re,json,hashlib,pathlib
from pypdf import PdfReader
root=pathlib.Path(__file__).resolve().parents[1]
files=list((root.parent/'verification/documents').glob('*.pdf'))+list((root/'documents').glob('*.pdf'))
out=[]; seen=set()
for file in sorted(files):
 for page_no,page in enumerate(PdfReader(file).pages,1):
  text=page.extract_text() or ''
  for line in re.split(r'(?<=[.;])\s+(?=[A-Z•])|\n\s*\n',text):
   excerpt=' '.join(line.split())
   if len(excerpt)<70 or len(excerpt)>1000 or not re.search(r'\b(must|shall|at least|minimum|equivalent)\b',excerpt,re.I): continue
   key=re.sub(r'\W+','',excerpt.lower())
   if key in seen:continue
   seen.add(key)
   out.append({'id':hashlib.sha256((file.name+str(page_no)+excerpt).encode()).hexdigest()[:16], 'document':str(file.relative_to(root.parent)), 'page':page_no,'original_text':excerpt,'status':'unreviewed_candidate','scope':'unknown','mandatory':'unknown','expression':None,'note':'Needs manual boundary, section, applicability, alternatives, version and tender mapping review.'})
(root/'data/requirement_candidates_unreviewed.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print('unreviewed candidates',len(out))
