import json,pathlib
root=pathlib.Path(__file__).resolve().parents[1]
old=json.loads((root.parent/'verification/requirements.json').read_text())
expr={
'euspa_t5':{'op':'or','args':[{'op':'eq','field':'iso27001_certificate','value':True},{'op':'eq','field':'iso27001_equivalent_accepted','value':True},{'op':'eq','field':'iso27001_compliant_accepted','value':True}]},
'hpc_f1':{'op':'or','args':[{'op':'gt','field':'turnover_two_year_average_eur','value':650000},{'op':'gt','field':'turnover_last_year_eur','value':650000}]},
'hpc_t1':{'op':'ge','field':'hpc_peer_review_similar_projects','value':1},
'eurofound_b2':{'op':'ge','field':'data_engineer_pipeline_years','value':3},
'euspa_t6':None}
for r in old:
 r['mandatory']='mandatory' if r['mandatory'] else 'unclear';r['expression']=expr[r['id']];r['origin']='real_document_manual';r['review_status']='partial_manual_review';r['scope']='staff' if r['id']=='eurofound_b2' else 'company';r['document']='../../verification/'+r['document'];r['exhaustive']=False
(root/'REQUIREMENTS_DATASET.json').write_text(json.dumps(old,ensure_ascii=False,indent=2)+'\n')
splits={'EUSPA/OP/04/25':'train','EUROHPC/2026/OP/0004':'valid','210901/8077':'test'}
for split in ('train','valid','test'):
 rows=[]
 for r in old:
  if splits[r['tender']]!=split:continue
  target={k:r[k] for k in ('type','scope','mandatory','expression')}
  rows.append({'messages':[{'role':'system','content':'Extract the requirement as JSON. Preserve alternatives and do not invent facts.'},{'role':'user','content':r['original_text']},{'role':'assistant','content':json.dumps(target,ensure_ascii=False)}],'metadata':{'tender':r['tender'],'requirement_id':r['id'],'origin':'real_document_manual','source_document':r['document'],'page':r['page'],'review_status':r['review_status']}})
 (root/'training'/f'{split}.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows))
 print(split,len(rows))
