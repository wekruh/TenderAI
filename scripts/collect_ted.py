import json,ssl,urllib.request,pathlib,calendar,time
import certifi
root=pathlib.Path(__file__).resolve().parents[1]/'data/raw/ted';root.mkdir(parents=True,exist_ok=True)
for year in (2024,2025,2026):
 for month in (2,5,8,11):
  end=calendar.monthrange(year,month)[1]
  p={'query':f'classification-cpv IN (72000000, 72200000, 72210000, 48000000) AND publication-date >= {year}{month:02}01 AND publication-date <= {year}{month:02}{end} SORT BY publication-date DESC','fields':['publication-number','publication-date','notice-title','classification-cpv','notice-type','form-type','buyer-name','procedure-identifier'],'page':1,'limit':25,'scope':'ALL','paginationMode':'PAGE_NUMBER'}
  tag=f'{year}-{month:02}';(root/f'{tag}-request.json').write_text(json.dumps(p,indent=2)); req=urllib.request.Request('https://api.ted.europa.eu/v3/notices/search',json.dumps(p).encode(),{'Content-Type':'application/json'})
  try:
   with urllib.request.urlopen(req,context=ssl.create_default_context(cafile=certifi.where()),timeout=40) as res: data=res.read()
   (root/f'{tag}-response.json').write_bytes(data); print(tag,len(json.loads(data)['notices']),flush=True)
  except Exception as e: print(tag,'ERROR',str(e),flush=True)
