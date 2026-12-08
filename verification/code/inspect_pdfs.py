import json, pathlib
from pypdf import PdfReader
base=pathlib.Path(__file__).resolve().parents[1]
results=[]
for p in sorted((base/'documents').glob('*.pdf')):
 try:
  reader=PdfReader(p); texts=[page.extract_text() or '' for page in reader.pages]
  results.append({'file':p.name,'pages':len(texts),'pages_over_200_chars':sum(len(t.strip())>200 for t in texts),'chars':sum(map(len,texts))})
  (base/'documents'/f'{p.stem}.txt').write_text('\f'.join(texts),encoding='utf8')
 except Exception as e: results.append({'file':p.name,'error':str(e)})
(base/'documents'/'text_inventory.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf8')
print(json.dumps(results,indent=2))
