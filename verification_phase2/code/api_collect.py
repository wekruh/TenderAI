import json,ssl,urllib.request,pathlib,certifi,collections
root=pathlib.Path(__file__).resolve().parents[1]/'api'; root.mkdir(exist_ok=True)
all=[]
for year in (2024,2025,2026):
 p={'query':f'(classification-cpv IN (72000000, 72200000, 72210000, 48000000)) AND publication-date >= {year}0101 AND publication-date <= {year}1231 SORT BY publication-date DESC','fields':['publication-number','publication-date','notice-title','classification-cpv','notice-type','form-type','buyer-name','procedure-identifier'],'page':1,'limit':100,'scope':'ALL','paginationMode':'PAGE_NUMBER'}
 (root/f'request_{year}.json').write_text(json.dumps(p,indent=2)); req=urllib.request.Request('https://api.ted.europa.eu/v3/notices/search',json.dumps(p).encode(),{'Content-Type':'application/json'}); data=urllib.request.urlopen(req,context=ssl.create_default_context(cafile=certifi.where()),timeout=50).read(); (root/f'response_{year}.json').write_bytes(data);all.extend(json.loads(data)['notices'])
(root/'notices_2024_2026.json').write_text(json.dumps(all,ensure_ascii=False,indent=2))
for t in ('competition','result','other'):
 v=[n for n in all if (n.get('form-type')==t if t!='other' else n.get('form-type') not in ('competition','result'))]
 (root/(t+'.json')).write_text(json.dumps(v,ensure_ascii=False,indent=2));print(t,len(v))
