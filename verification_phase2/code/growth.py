import json,pathlib,copy
from engine import assess
root=pathlib.Path(__file__).resolve().parents[1]
req=json.loads((root/'REQUIREMENTS_DATASET.json').read_text())
req=[r for r in req if r['tender']!='210901/8077']
profiles={'Alpha':{'iso27001_certificate':False,'iso27001_equivalent_accepted':False,'iso27001_compliant_accepted':False,'turnover_last_year_eur':400000,'turnover_two_year_average_eur':400000,'hpc_peer_review_similar_projects':0},'Beta':{'iso27001_certificate':False,'iso27001_equivalent_accepted':False,'iso27001_compliant_accepted':False,'turnover_last_year_eur':800000,'turnover_two_year_average_eur':800000,'hpc_peer_review_similar_projects':1},'Gamma':{'iso27001_certificate':True,'iso27001_equivalent_accepted':False,'iso27001_compliant_accepted':False,'turnover_last_year_eur':800000,'turnover_two_year_average_eur':800000,'hpc_peer_review_similar_projects':0}}
scenarios={'baseline':{},'iso27001':{'iso27001_certificate':True},'iso9001':{'iso9001_certificate':True},'staff':{'data_engineer_pipeline_years':3},'technical':{'technical_capacity':True},'combined':{'iso27001_certificate':True,'iso9001_certificate':True,'data_engineer_pipeline_years':3,'technical_capacity':True}}
out=[]
for name,base in profiles.items():
 old=assess(req,base)
 for scenario,changes in scenarios.items():
  now=assess(req,{**base,**changes}); cleared=sorted(set(old['unmet']) & set(now['met']))
  tenders=sorted({r['tender'] for r in req if r['id'] in cleared})
  out.append({'profile':name,'scenario':scenario,'resolved_requirements':cleared,'tenders_with_resolved_selected_barriers':tenders,'count':len(tenders),'met':now['met'],'unmet':now['unmet'],'unknown':now['unknown']})
(root/'data/growth_results.json').write_text(json.dumps({'synthetic_profiles':profiles,'scenarios':scenarios,'results':out},indent=2,ensure_ascii=False)+'\n')
for r in out:print(r['profile'],r['scenario'],r['count'],r['resolved_requirements'])
