from app.presentation_mode import show_details
import sys,pathlib,json,csv,io,subprocess,os,shutil
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import streamlit as st
from database.store import initialize,seed,record_review,import_reviews
from database.requirement_reviews import linked_requirements, record_linked_review, apply_linked_reviews
from core.growth.compare import compare_growth
from app.flow_ui import review_label, status_label
from app.theme import page_header, apply_styles
st.set_page_config(page_title='TenderAI',layout='wide')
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
def _render_selected(page):
    if page in ('Problem & value', 'Architecture', 'Results', 'Limitations'):
        from app.results_page import render
        render(st, page)
        return
    with st.container(width=1080):
        _render_workflow(page)


def _render_workflow(page):
    if page=='Flow':
     from app.flow_page import render
     render(st,c)
    elif page=='Review':
     page_header(st, 'Review', 'Review extracted requirements against their original sources. Only genuine human review counts as approval.')
     from app.requirement_review import render_source_review
     render_source_review(st, c)
     stats=c.execute('select status,count(*) n from review_candidates group by status').fetchall()
     status_labels={'unreviewed':'Draft (not human reviewed)','approved':'Approved','rejected':'Rejected',
                    'uncertain':'Uncertain','summary_reviewed':'Human-reviewed summary · rule pending'}
     st.write(' · '.join(f"{status_labels.get(r['status'],r['status'])} {r['n']}" for r in stats) or 'No review candidates.')
     filters, candidates = st.columns([1, 2])
     status = filters.selectbox('Status', list(status_labels), format_func=status_labels.get)
     query = st.text_input('Find candidate by document or source text').strip()
     rows = [dict(r) for r in c.execute(
         'select * from review_candidates where status=? and (document like ? or original_text like ?) limit 500',
         (status, '%' + query + '%', '%' + query + '%')).fetchall()]
     if rows:
      order = {r['id']: i for i, r in enumerate(rows, 1)}
      def candidate_label(row):
       return f"{order[row['id']]} · {pathlib.PureWindowsPath(row['document']).name}, p. {row['page']}"
      item = candidates.selectbox('Candidate', rows, format_func=candidate_label)
      st.markdown('**Original text**')
      st.text(item['original_text'])
      path=ROOT/item['document']
      if path.exists():
       import hashlib
       did=hashlib.sha256(path.read_bytes()).hexdigest();context=c.execute('select text from pages where document_id=? and page=?',(did,item['page'])).fetchone()
       if context:
        with st.expander('Page context'):
         st.text(context[0])
      with (st.expander('Details · source and structured JSON') if show_details() else st.container()):
       st.text(f"{item['id']} · {item['document']}, p. {item['page']}")
       structured = st.text_area('Structured JSON (type, scope, obligation, condition)', item['structured_json'] or '{}')
      linked = linked_requirements(c, item)
      linked_id = None
      expression = None
      source_review = c.execute('''select 1 from requirement_review_links l join review_events e
                                   on e.id=l.event_id where e.candidate_id=? limit 1''',
                                (item['id'],)).fetchone()
      if source_review and not linked:
       st.info('Update this decision in Review source-backed requirements.')
      if linked:
       from core.decision_engine.source_proposals import proposal_for
       linked_id = st.selectbox('Link decision to requirement', [r['id'] for r in linked])
       selected = next(r for r in linked if r['id'] == linked_id)
       proposal = proposal_for(selected)
       st.caption('Check the source, scope and expression before approving this requirement.')
       expression_text = st.text_area(
           'Reviewed expression JSON',
           json.dumps(proposal['expression'] if proposal else {}, ensure_ascii=False, indent=2),
           key='review_expression_' + item['id'] + '_' + linked_id)
      review_col, notes_col = st.columns([1, 2])
      reviewer = review_col.text_input('Reviewer name')
      notes = notes_col.text_input('Notes')
      a,b,d=st.columns(3)
      for col,label,value in [(a,'Approve','approved'),(b,'Reject','rejected'),(d,'Uncertain','uncertain')]:
       if col.button(label, type='primary' if value == 'approved' else 'secondary'):
        try:
         if source_review and not linked_id:
          raise ValueError('Update this decision in Review source-backed requirements.')
         if linked_id:
          expression = json.loads(expression_text) if value == 'approved' else None
          record_linked_review(c,item['id'],linked_id,reviewer,value,expression,notes)
         else: record_review(c,item['id'],reviewer,value,structured,notes)
         st.rerun()
        except (ValueError,json.JSONDecodeError) as e:st.error(str(e))
      st.caption('Skip: select another record from the list. Edit: change the JSON field and save the status.')
     export=[dict(x) for x in c.execute('select * from review_candidates')]
     jsonl_export, csv_export = st.columns(2)
     jsonl_export.download_button('Download JSONL','\n'.join(json.dumps(x,ensure_ascii=False) for x in export),file_name='review.jsonl')
     if export:
      buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=export[0].keys());w.writeheader();w.writerows(export);csv_export.download_button('Download CSV',buf.getvalue(),file_name='review.csv')
     st.subheader('Import team reviews')
     st.caption('Use a JSONL or CSV export only from a team member you trust; reviewer names in the file cannot be verified. Conflicting or missing records are not changed.')
     upload=st.file_uploader('Review file',type=['jsonl','csv'])
     if upload and st.button('Import reviews', type='primary'):
      try:
       text=upload.getvalue().decode('utf-8-sig')
       records=list(csv.DictReader(io.StringIO(text))) if upload.name.lower().endswith('.csv') else [json.loads(line) for line in text.splitlines() if line.strip()]
       counts = import_reviews(c, records)
       st.write(' · '.join(f"{name.replace('_', ' ').capitalize()} {count}" for name, count in counts.items()))
      except (ValueError,TypeError,UnicodeError,csv.Error) as e:st.error(str(e))
    elif page=='Notices':
     page_header(st, 'Notices', 'Retrieve live public procurement notices through the TED API and store them in SQLite. Notices and specifications are not automatically matched.')
     from app.ted_panel import render_live_search
     render_live_search(st,c)
     from app.ted_panel import render_saved_notices
     render_saved_notices(st, c)
    elif page=='Company and scenario':
     page_header(st, 'Company and scenario', 'Compare current capabilities with hypothetical company improvements. Results use locally stored examined criteria and show their review status.')
     st.subheader('Company profile')
     company_name, company_type = st.columns([2, 1], vertical_alignment='bottom')
     name = company_name.text_input('Company name')
     synthetic = company_type.checkbox('Synthetic company', value=True)
     with (st.expander('Details · company facts') if show_details() else st.container()):
      facts = st.text_area('Company facts JSON', value='{}', key='growth_facts')
      st.caption('Example: {"iso27001_certificate": {"value": true}}')
     if st.button('Save company profile', type='primary'):
      try:
       profile=json.loads(facts)
       if not name.strip():raise ValueError('Company name is required')
       if not isinstance(profile,dict):raise ValueError('Company facts must be a JSON object')
       c.execute('insert into companies values(?,?,?,?) on conflict(id) do update set name=excluded.name,profile_json=excluded.profile_json,synthetic=excluded.synthetic',(name,name,json.dumps(profile,ensure_ascii=False),int(synthetic)));c.commit();st.success('Profile saved.')
      except (ValueError,TypeError) as e:st.error(str(e))
     st.subheader('Hypothetical investment')
     scenario, costs, currencies = st.columns([2, 2, 1])
     scenario_name = scenario.text_input('Investment scenario name', value='Scenario 1')
     cost = costs.number_input('Hypothetical investment cost', min_value=0.0)
     currency = currencies.text_input('Currency', value='EUR')
     with (st.expander('Details · hypothetical changes') if show_details() else st.container()):
      changes = st.text_area('Hypothetical changes JSON', value='{}', key='growth_changes')
     companies=[dict(r) for r in c.execute('select * from companies order by name,id')]
     if companies:
      selection, save = st.columns([3, 1], vertical_alignment='bottom')
      company=selection.selectbox('Company',companies,format_func=lambda x:x['name']+(' (synthetic)' if x['synthetic'] else ''))
      if save.button('Save scenario'):
       try:
        change_data=json.loads(changes)
        if not scenario_name.strip():raise ValueError('Scenario name is required')
        if not isinstance(change_data,dict):raise ValueError('Changes must be a JSON object')
        scenario_id=company['id']+':'+scenario_name
        c.execute('insert into scenarios(id,company_id,name,changes_json,cost_amount,cost_currency) values(?,?,?,?,?,?) on conflict(id) do update set changes_json=excluded.changes_json,cost_amount=excluded.cost_amount,cost_currency=excluded.cost_currency',(scenario_id,company['id'],scenario_name,json.dumps(change_data,ensure_ascii=False),cost,currency));c.commit();st.success('Scenario saved.')
       except (ValueError,TypeError) as e:st.error(str(e))
      saved=[dict(r) for r in c.execute('select * from scenarios where company_id=? order by name,id',(company['id'],))]
      choices, action = st.columns([3, 1], vertical_alignment='bottom')
      selected=choices.multiselect('Compare selected investments',saved,format_func=lambda x:x['name'],key='growth_selected')
      if action.button('Compare scenarios', type='primary'):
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
        reqs=apply_linked_reviews(c, reqs)
        scenarios=[{'id':s['id'],'name':s['name'],'changes':json.loads(s['changes_json'])} for s in selected]
        output=compare_growth(reqs,profile,scenarios)
        conflicts=output['results'].get('Combined scenario',{}).get('conflicts',[])
        for conflict in conflicts:
         st.warning(f"Conflicting values for {conflict['field']}: {', '.join(conflict['scenario_names'])}. Conflicting values were treated as Unknown.")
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
            details.append({'Procedure':key[0],'Lot':key[1] or 'General','Criterion':criterion['text'],'Baseline status':status_label(before) if label!='Baseline' else '—','Status':status_label(criterion['status']),'Hypothetical':criterion['hypothetical'],'Scenario(s)':', '.join(criterion['scenario_names']),'Document':criterion['provenance']['document'],'Page':criterion['provenance']['page'],'Version':criterion['provenance']['version'],'Review status':review_label(criterion['provenance']['review_status'])})
         if details:
          if show_details():
              with st.expander('Details · criteria and sources'):
               st.dataframe(details, width='stretch', hide_index=True)
         if label in output['deltas']:
          delta=output['deltas'][label]
          for title, key in [('Opportunities newly satisfying all examined criteria', 'opportunities_moved_to_all_examined_satisfied'),
                             ('Criteria newly satisfied', 'criteria_newly_met'), ('Criteria still not satisfied', 'criteria_still_unmet'),
                             ('Criteria with unknown status', 'criteria_still_unknown')]:
           st.write(title, len(delta[key]))
           if delta[key]:
            with st.expander('Details · ' + title.lower()):
             st.json(delta[key])
       except (ValueError,TypeError) as e:st.error(str(e))
     else:st.info('Save a company profile first.')
     st.caption('This comparison uses only local, source-backed criteria and displayed review statuses. Unknown or missing facts are never counted as satisfied; results do not establish complete eligibility or predict winning.')
    elif page=='Requirement extraction (fine-tuned)':
        page_header(st, 'Requirement extraction', 'Compare base and fine-tuned model outputs on real tender requirements. Extracted conditions require human review.')
        from app.extraction_page import render
        render(st)
    elif page=='Upload document':
     page_header(st, 'Upload document', 'Upload, process and index new tender documents locally. Their content and scope require human review.')
     from app.upload_page import render
     render(st,c)
    elif page=='Source search':
     page_header(st, 'Source search', 'Compare retrieval configurations and inspect relevant source passages. Search results require human review.')
     from app.search_cache import get_search
     procedures=[r[0] for r in c.execute('select distinct procedure_id from documents where procedure_id is not null and trim(procedure_id)!=? order by procedure_id',('',)).fetchall()]
     procedure_col, lot_col = st.columns([3, 1])
     procedure=procedure_col.selectbox('Procedure',['All']+procedures)
     procedure_ids=None if procedure=='All' else [procedure]
     lot_sql='select distinct lot_id from documents where lot_id is not null and trim(lot_id)!=?'
     lot_params=['']
     if procedure_ids:lot_sql+=' and procedure_id=?';lot_params.append(procedure)
     lot_sql+=' order by lot_id'
     lot_options=[r[0] for r in c.execute(lot_sql,lot_params).fetchall()]
     lot_choice=lot_col.selectbox('Lot',['All']+lot_options) if lot_options else 'All'
     lot=None if lot_choice=='All' else lot_choice
     active_scope={'procedure':procedure,'lot':lot_choice}
     st.caption(f"Active scope: procedure: {procedure}; lot: {lot_choice}")
     entry, action = st.columns([4, 1], vertical_alignment='bottom')
     q = entry.text_input('Question')
     with st.expander('Advanced search settings'):
      strategy = st.selectbox('Chunking strategy', ['fixed', 'section'], index=0, format_func=lambda x: 'Fixed' if x=='fixed' else 'Section')
      search_a, search_b = st.columns(2)
      hybrid = search_a.checkbox('Hybrid search', True)
      parent = search_b.checkbox('Parent page context', True)
      focus = search_a.checkbox('Criterion and page focus', True, disabled=not parent)
      rerank = search_b.checkbox('Reranking', True, help='A cross-encoder re-scores the candidates; its rank is fused with the search rank.')
     search_signature=json.dumps([q,strategy,hybrid,parent,focus,rerank,active_scope],ensure_ascii=False)
     if st.session_state.get('search_signature') not in (None,search_signature):
      for key in ('hits','pre_rerank','query','scope_unknown_skipped','rerank_warning','active_scope'):
       st.session_state.pop(key,None)
     if action.button('Search sources', type='primary') and q:
      from core.generation.scoped_qa import named_comparison_procedures
      comparison = named_comparison_procedures(q, procedure_ids or procedures)
      search_scope = comparison if comparison else procedure_ids
      s=get_search();hits=s.search(q,strategy=strategy,hybrid=hybrid,parent=parent,rerank=rerank,rerank_mode='fuse',focus=focus,procedure_ids=search_scope,lot=lot);st.session_state['hits']=hits;st.session_state['pre_rerank']=getattr(hits,'pre_rerank',None);st.session_state['query']=q;st.session_state['scope_unknown_skipped']=hits.scope_unknown_documents_skipped;st.session_state['rerank_warning']=hits.rerank_warning;st.session_state['active_scope']=active_scope;st.session_state['search_signature']=search_signature
     if 'hits' in st.session_state:
      skipped=st.session_state.get('scope_unknown_skipped',0)
      if skipped:st.caption(f"Skipped {skipped} {'document' if skipped == 1 else 'documents'} with unknown scope metadata.")
      if st.session_state.get('rerank_warning'):st.warning(st.session_state['rerank_warning'])
     if 'hits' in st.session_state:
      hits=st.session_state['hits'];q=st.session_state['query']
      from core.generation.answer import document_names
      names=document_names()
      from app.flow_ui import render_rerank_comparison
      if hits:
       from app.answer_panel import render_answer
       render_answer(st,q,hits,conn=c)
      for h in hits:
       score=h.get('fused_score')
       if score is None:score=h.get('rerank_score')
       if score is None:score=h['retrieval_score']
       doc = names.get(h['document_id']) or h.get('document_name') or 'Document'
       with st.expander(f"{doc}, p. {h['page']} · score {round(score, 4)}"):
        st.text(h['context'][:1000])
      st.caption('Search results are not an eligibility decision.')
      render_rerank_comparison(st, st.session_state.get('pre_rerank'), hits, names)


apply_styles(st)
st.logo(str(ROOT / 'app' / 'tenderai-wordmark.svg'), size='large', link=None, icon_image=str(ROOT / 'app' / 'tenderai-wordmark.svg'))
_pages = {
    'Problem & value': st.Page(lambda: _render_selected('Problem & value'), title='Problem & value', url_path='problem-value', default=True),
    'Architecture': st.Page(lambda: _render_selected('Architecture'), title='Architecture', url_path='architecture'),
    'Live demo': st.Page(lambda: _render_selected('Flow'), title='Live demo', url_path='live-demo'),
    'Results': st.Page(lambda: _render_selected('Results'), title='Results', url_path='results'),
    'Limitations': st.Page(lambda: _render_selected('Limitations'), title='Limitations', url_path='limitations'),
    'Review': st.Page(lambda: _render_selected('Review'), title='Review', url_path='review'),
    'Notices': st.Page(lambda: _render_selected('Notices'), title='Notices', url_path='notices'),
    'Company and scenario': st.Page(lambda: _render_selected('Company and scenario'), title='Company and scenario', url_path='company-scenario'),
    'Requirement extraction': st.Page(lambda: _render_selected('Requirement extraction (fine-tuned)'), title='Requirement extraction', url_path='requirement-extraction'),
    'Source search': st.Page(lambda: _render_selected('Source search'), title='Source search', url_path='source-search'),
    'Upload document': st.Page(lambda: _render_selected('Upload document'), title='Upload document', url_path='upload-document'),
}
_sections = {
    'Presentation': [_pages[name] for name in ('Problem & value', 'Architecture', 'Live demo', 'Results', 'Limitations')],
    'Tools': [_pages[name] for name in ('Source search', 'Notices', 'Requirement extraction')],
    'Additional tools': [_pages[name] for name in ('Review', 'Company and scenario', 'Upload document')],
}
# Register every page for routing and deep links. Show the extra sidebar links
# only when the tools launcher is selected.
nav = st.navigation([page for pages in _sections.values() for page in pages], position='hidden')
from app.sidebar_navigation import render_sidebar
if os.environ.get('TENDERAI_DEMO_STATE') and not show_details():
    _sections['Tools'] = [_pages[name] for name in ('Notices', 'Requirement extraction')]
render_sidebar(st, _sections, show_additional=show_details())
nav.run()
