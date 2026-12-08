#!/usr/bin/env python3
"""Kısmi seçilmiş kriterler için karşıolgusal deney; uygunluk kararı değildir."""
import json
from pathlib import Path
D=Path(__file__).resolve().parents[1]
requirements=json.loads((D/'requirements.json').read_text())
profiles={
 'Alfa':{'iso27001':False,'iso_equivalent':False,'iso_compliant':False,'peer_reference':False,'turnover_eur':400000},
 'Beta':{'iso27001':False,'iso_equivalent':False,'iso_compliant':False,'peer_reference':True,'turnover_eur':900000},
 'Gamma':{'iso27001':True,'iso_equivalent':False,'iso_compliant':False,'peer_reference':False,'turnover_eur':800000},
}
scenarios={'mevcut':{},'iso27001':{'iso27001':True},'iso9001':{'iso9001':True},'uzman':{'expert':True},'teknik':{'technical':True},'birlesik':{'iso27001':True,'iso9001':True,'expert':True,'technical':True}}
def evaluate(profile, tender):
 if tender=='EUSPA/OP/04/25': return profile['iso27001'] or profile['iso_equivalent'] or profile['iso_compliant']
 if tender=='EUROHPC/2026/OP/0004': return profile['peer_reference'] and profile['turnover_eur']>650000
 raise ValueError(tender)
ids=['EUSPA/OP/04/25','EUROHPC/2026/OP/0004']
rows=[]
for name,base in profiles.items():
 before={i for i in ids if evaluate(base,i)}
 for scenario,changes in scenarios.items():
  after={i for i in ids if evaluate({**base,**changes},i)}
  rows.append({'profile':name,'scenario':scenario,'selected_criteria_passed':sorted(after),'extra_tenders':sorted(after-before),'extra_count':len(after-before),'status':'TAM KAPSAM BİLİNMİYOR'})
(D/'growth_results.json').write_text(json.dumps({'profiles_synthetic':profiles,'scenarios_synthetic':scenarios,'selected_tenders':ids,'results':rows},ensure_ascii=False,indent=2)+'\n')
for row in rows: print(row['profile'],row['scenario'],'ek:',row['extra_count'],', '.join(row['extra_tenders']))
