import sys,pathlib,json,csv,io,subprocess,os,shutil
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import streamlit as st
from database.store import initialize,seed,record_review,import_reviews
from core.growth.compare import compare_growth
st.set_page_config(page_title='TenderAI',layout='wide');st.title('TenderAI — research prototype')
@st.cache_resource
def _database():
    conn = initialize()
    try:
        seed(conn)
    except Exception:
        conn.rollback()
        conn.close()
        raise
    return conn

c=_database()
page=st.sidebar.radio('Page',['Flow','Review','Notices','Company and scenario','Requirement extraction (fine-tuned)','Source search','Upload document'])
if page=='Flow':
 from app.flow_page import render
 render(st,c)
elif page=='Review':
 st.caption('Only genuine human review counts as approval. Edit candidates and check their source context first.')
 stats=c.execute('select status,count(*) n from review_candidates group by status').fetchall()
 status_labels={'unreviewed':'Draft (not human reviewed)','approved':'Approved','rejected':'Rejected','uncertain':'Uncertain'}
 st.write({status_labels.get(r['status'],r['status']):r['n'] for r in stats})
 status=st.selectbox('Status',list(status_labels),format_func=status_labels.get);rows=[dict(r) for r in c.execute('select * from review_candidates where status=? limit 500',(status,)).fetchall()]
 if rows:
  item=st.selectbox('Candidate',rows,format_func=lambda r:f"{r['id']} | {r['document']} | p.{r['page']}");st.write('Source:',item['document'],'p.',item['page']);st.text_area('Original text',item['original_text'],height=150,disabled=True)
  path=ROOT/item['document']
  if path.exists():
   import hashlib
   did=hashlib.sha256(path.read_bytes()).hexdigest();context=c.execute('select text from pages where document_id=? and page=?',(did,item['page'])).fetchone()
   if context:st.text_area('Page context',context[0],height=200,disabled=True)
  reviewer=st.text_input('Reviewer name');structured=st.text_area('Structured JSON (type, scope, obligation, condition)',item['structured_json'] or '{}');notes=st.text_input('Notes')
  a,b,d=st.columns(3)
  for col,label,value in [(a,'Approve','approved'),(b,'Reject','rejected'),(d,'Uncertain','uncertain')]:
   if col.button(label):
    try:record_review(c,item['id'],reviewer,value,structured,notes);st.rerun()
    except (ValueError,json.JSONDecodeError) as e:st.error(str(e))
  st.caption('Skip: select another record from the list. Edit: change the JSON field and save the status.')
 export=[dict(x) for x in c.execute('select * from review_candidates')];st.download_button('Download JSONL','\n'.join(json.dumps(x,ensure_ascii=False) for x in export),file_name='review.jsonl')
 if export:
  buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=export[0].keys());w.writeheader();w.writerows(export);st.download_button('Download CSV',buf.getvalue(),file_name='review.csv')
 st.divider();st.subheader('Import team reviews')
 st.caption('Use a JSONL or CSV export only from a team member you trust; reviewer names in the file cannot be verified. Conflicting or missing records are not changed.')
 upload=st.file_uploader('Review file',type=['jsonl','csv'])
 if upload and st.button('Import reviews'):
  try:
   text=upload.getvalue().decode('utf-8-sig')
   records=list(csv.DictReader(io.StringIO(text))) if upload.name.lower().endswith('.csv') else [json.loads(line) for line in text.splitlines() if line.strip()]
   st.success('Import result: '+str(import_reviews(c,records)))
  except (ValueError,TypeError,UnicodeError,csv.Error) as e:st.error(str(e))
elif page=='Notices':
 from app.ted_panel import render_live_search
 render_live_search(st,c)
 form=st.selectbox('Notice type',['all','competition','result']);rows=c.execute('select id,published,form_type,procedure_id from notices '+('where form_type=?' if form!='all' else '')+' limit 100',() if form=='all' else (form,)).fetchall();st.dataframe([dict(r) for r in rows]);st.caption('Notices and specification records are not automatically matched.')
elif page=='Company and scenario':
 st.subheader('Company profile and hypothetical investments')
 st.caption('Only locally stored, human reviewed or extracted criteria are used; each record shows its review status.')
 name=st.text_input('Company name');synthetic=st.checkbox('Synthetic company',value=True);facts=st.text_area('Company facts JSON',value='{}',key='growth_facts')
 st.caption('Example: {"iso27001_certificate": {"value": true}, "turnover_eur": {"value": 700000, "currency": "EUR"}}')
 if st.button('Save company profile'):
  try:
   profile=json.loads(facts)
   if not name.strip():raise ValueError('Company name is required')
   if not isinstance(profile,dict):raise ValueError('Company facts must be a JSON object')
   c.execute('insert into companies values(?,?,?,?) on conflict(id) do update set name=excluded.name,profile_json=excluded.profile_json,synthetic=excluded.synthetic',(name,name,json.dumps(profile,ensure_ascii=False),int(synthetic)));c.commit();st.success('Profile saved.')
  except (ValueError,TypeError) as e:st.error(str(e))
 scenario_name=st.text_input('Investment scenario name',value='Scenario 1');changes=st.text_area('Hypothetical changes JSON',value='{}',key='growth_changes');cost=st.number_input('Hypothetical investment cost',min_value=0.0);currency=st.text_input('Currency',value='EUR')
 companies=[dict(r) for r in c.execute('select * from companies order by name,id')]
 if companies:
  company=st.selectbox('Company',companies,format_func=lambda x:x['name']+(' (synthetic)' if x['synthetic'] else ''))
  if st.button('Save scenario'):
   try:
    change_data=json.loads(changes)
    if not scenario_name.strip():raise ValueError('Scenario name is required')
    if not isinstance(change_data,dict):raise ValueError('Changes must be a JSON object')
    scenario_id=company['id']+':'+scenario_name
    c.execute('insert into scenarios(id,company_id,name,changes_json,cost_amount,cost_currency) values(?,?,?,?,?,?) on conflict(id) do update set changes_json=excluded.changes_json,cost_amount=excluded.cost_amount,cost_currency=excluded.cost_currency',(scenario_id,company['id'],scenario_name,json.dumps(change_data,ensure_ascii=False),cost,currency));c.commit();st.success('Scenario saved.')
   except (ValueError,TypeError) as e:st.error(str(e))
  saved=[dict(r) for r in c.execute('select * from scenarios where company_id=? order by name,id',(company['id'],))]
  selected=st.multiselect('Compare selected investments',saved,format_func=lambda x:x['name'],key='growth_selected')
  if st.button('Compare scenarios'):
   try:
    profile=json.loads(company['profile_json'])
    reqs=[]
    rows=c.execute('''select r.*,d.source_url,d.version,d.procedure_id as document_procedure_id,d.lot_id as document_lot_id from requirements r left join documents d on d.id=r.document_id order by r.procedure_id,coalesce(r.lot_id,''),r.id,r.document_id''').fetchall()
    for row in rows:
     item=dict(row)
     if item.get('expression_json'):
      try:item['expression']=json.loads(item['expression_json'])
      except (ValueError,TypeError):item['expression']=None
     item['document_name']=item.get('source_url') or item.get('document_id')
     reqs.append(item)
    scenarios=[{'id':s['id'],'name':s['name'],'changes':json.loads(s['changes_json'])} for s in selected]
    output=compare_growth(reqs,profile,scenarios)
    conflicts=output['results'].get('Combined scenario',{}).get('conflicts',[])
    for conflict in conflicts:
     st.warning(f"Conflicting values for {conflict['field']}: {', '.join(conflict['scenario_names'])}. The last scenario's value was used ({conflict['values'][-1]!r}).")
    st.subheader('Results — examined criteria')
    for label,result in output['results'].items():
     st.markdown('#### '+label)
     st.write('Unique examined opportunities (procedure + lot):',result['opportunity_count'])
     st.dataframe([{'Procedure':o['procedure_id'],'Lot':o['lot_id'] or 'General','Satisfied':o['counts']['satisfied'],'Not satisfied':o['counts']['not_satisfied'],'Unknown':o['counts']['unknown'],'Not applicable':o['counts']['not_applicable'],'All examined criteria satisfied':o['all_examined_satisfied']} for o in result['opportunities']],use_container_width=True)
     details=[]
     baseline_by_key={(o['procedure_id'],o['lot_id'] or ''):o for o in output['results']['Baseline']['opportunities']}
     current_by_key={(o['procedure_id'],o['lot_id'] or ''):o for o in result['opportunities']}
     for key,opportunity in current_by_key.items():
      prior={x['id']:x for x in baseline_by_key[key]['requirements']}
      for criterion in opportunity['requirements']:
       before=prior[criterion['id']]['status']
       if label=='Baseline' or before!=criterion['status'] or criterion['hypothetical']:
        details.append({'Procedure':key[0],'Lot':key[1] or 'General','Criterion':criterion['text'],'Baseline status':before if label!='Baseline' else '—','Status':criterion['status'],'Hypothetical':criterion['hypothetical'],'Scenario(s)':', '.join(criterion['scenario_names']),'Document':criterion['provenance']['document'],'Page':criterion['provenance']['page'],'Version':criterion['provenance']['version'],'Review status':criterion['provenance']['review_status']})
     if details:st.dataframe(details,use_container_width=True)
     if label in output['deltas']:
      delta=output['deltas'][label]
      st.write('Opportunities newly satisfying all examined criteria:',delta['opportunities_moved_to_all_examined_satisfied'])
      st.write('Criteria newly satisfied:',delta['criteria_newly_met'])
      st.write('Criteria still not satisfied:',delta['criteria_still_unmet'])
      st.write('Criteria with unknown status:',delta['criteria_still_unknown'])
   except (ValueError,TypeError) as e:st.error(str(e))
 else:st.info('Save a company profile first.')
 st.warning('This comparison uses only local, source-backed criteria and displayed review statuses. Unknown or missing facts are never counted as satisfied; results do not establish complete eligibility or predict winning.')
elif page=='Requirement extraction (fine-tuned)':
    from app.extraction_page import render
    render(st)
elif page=='Upload document':
 from app.upload_page import render
 render(st,c)
else:
 st.warning('Search results are source chunks that have not been human reviewed.')
 from app.search_cache import get_search
 procedures=[r[0] for r in c.execute('select distinct procedure_id from documents where procedure_id is not null and trim(procedure_id)!=? order by procedure_id',('',)).fetchall()]
 procedure=st.selectbox('Procedure',['All']+procedures)
 procedure_ids=None if procedure=='All' else [procedure]
 lot_sql='select distinct lot_id from documents where lot_id is not null and trim(lot_id)!=?'
 lot_params=['']
 if procedure_ids:lot_sql+=' and procedure_id=?';lot_params.append(procedure)
 lot_sql+=' order by lot_id'
 lot_options=[r[0] for r in c.execute(lot_sql,lot_params).fetchall()]
 lot_choice=st.selectbox('Lot',['All']+lot_options) if lot_options else 'All'
 lot=None if lot_choice=='All' else lot_choice
 active_scope={'procedure':procedure,'lot':lot_choice}
 st.caption(f"Active scope: procedure: {procedure}; lot: {lot_choice}")
 strategy=st.selectbox('Chunking strategy',['fixed','section'],index=0,format_func=lambda x:'Fixed' if x=='fixed' else 'Section')
 q=st.text_input('Question');hybrid=st.checkbox('Hybrid search',True);parent=st.checkbox('Parent page context',True);focus=st.checkbox('Criterion and page focus',True,disabled=not parent);rerank=st.checkbox('Reranking',False)
 search_signature=json.dumps([q,strategy,hybrid,parent,focus,rerank,active_scope],ensure_ascii=False)
 if st.session_state.get('search_signature') not in (None,search_signature):
  for key in ('hits','pre_rerank','query','scope_unknown_skipped','rerank_warning','active_scope'):
   st.session_state.pop(key,None)
 if st.button('Search sources') and q:
  from core.generation.scoped_qa import named_comparison_procedures
  comparison = named_comparison_procedures(q, procedure_ids or procedures)
  search_scope = comparison if comparison else procedure_ids
  s=get_search();hits=s.search(q,strategy=strategy,hybrid=hybrid,parent=parent,rerank=rerank,focus=focus,procedure_ids=search_scope,lot=lot);st.session_state['hits']=hits;st.session_state['pre_rerank']=getattr(hits,'pre_rerank',None);st.session_state['query']=q;st.session_state['scope_unknown_skipped']=hits.scope_unknown_documents_skipped;st.session_state['rerank_warning']=hits.rerank_warning;st.session_state['active_scope']=active_scope;st.session_state['search_signature']=search_signature
 if 'hits' in st.session_state:
  st.caption('Active scope: '+str(st.session_state.get('active_scope',active_scope)))
  skipped=st.session_state.get('scope_unknown_skipped',0)
  if skipped:st.info(f'Skipped {skipped} documents with unknown scope metadata.')
  if st.session_state.get('rerank_warning'):st.warning(st.session_state['rerank_warning'])
 if 'hits' in st.session_state:
  hits=st.session_state['hits'];q=st.session_state['query']
  from core.generation.answer import document_names
  names=document_names()
  from app.flow_ui import render_rerank_comparison
  render_rerank_comparison(st,st.session_state.get('pre_rerank'),hits,names)
  for h in hits:
   score=h.get('rerank_score')
   if score is None:score=h['retrieval_score']
   st.write('Document',names.get(h['document_id'],h['document_id'][:12]),'p.',h['page'],'score',round(score,4));st.text(h['context'][:1000])
  st.caption('Search results are not an eligibility decision.')
  if hits:
   from app.answer_panel import render_answer
   render_answer(st,q,hits,conn=c)
