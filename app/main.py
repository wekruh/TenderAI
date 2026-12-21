import sys,pathlib,json,csv,io,subprocess,os,shutil
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import streamlit as st
from database.store import initialize,seed,record_review,import_reviews
from core.growth.compare import compare_growth
st.set_page_config(page_title='TenderAI',layout='wide');st.title('TenderAI — araştırma prototipi')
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
page=st.sidebar.radio('Modül',['Akış','İnceleme','İlanlar','Şirket ve senaryo','Şart çıkarma (fine-tuned)','Kaynaklı arama','Belge yükle'])
if page=='Akış':
 from app.flow_page import render
 render(st,c)
elif page=='İnceleme':
 st.caption('Yalnızca gerçek insan incelemesi onay sayılır. Önce adayları düzenleyin ve kaynak bağlamını kontrol edin.')
 stats=c.execute('select status,count(*) n from review_candidates group by status').fetchall();st.write({r['status']:r['n'] for r in stats})
 status=st.selectbox('Durum',['unreviewed','approved','rejected','uncertain']);rows=[dict(r) for r in c.execute('select * from review_candidates where status=? limit 500',(status,)).fetchall()]
 if rows:
  item=st.selectbox('Aday',rows,format_func=lambda r:f"{r['id']} | {r['document']} | s.{r['page']}");st.write('Kaynak:',item['document'],'sayfa',item['page']);st.text_area('Özgün metin',item['original_text'],height=150,disabled=True)
  path=ROOT/item['document']
  if path.exists():
   import hashlib
   did=hashlib.sha256(path.read_bytes()).hexdigest();context=c.execute('select text from pages where document_id=? and page=?',(did,item['page'])).fetchone()
   if context:st.text_area('Sayfa bağlamı',context[0],height=200,disabled=True)
  reviewer=st.text_input('İnceleyen kişi');structured=st.text_area('Yapılandırılmış JSON (tür, kapsam, zorunluluk, koşul)',item['structured_json'] or '{}');notes=st.text_input('Not')
  a,b,d=st.columns(3)
  for col,label,value in [(a,'Approve','approved'),(b,'Reject','rejected'),(d,'Uncertain','uncertain')]:
   if col.button(label):
    try:record_review(c,item['id'],reviewer,value,structured,notes);st.rerun()
    except (ValueError,json.JSONDecodeError) as e:st.error(str(e))
  st.caption('Skip: listeden başka bir kayıt seçin. Edit: JSON alanını değiştirip durum kaydedin.')
 export=[dict(x) for x in c.execute('select * from review_candidates')];st.download_button('JSONL indir','\n'.join(json.dumps(x,ensure_ascii=False) for x in export),file_name='review.jsonl')
 if export:
  buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=export[0].keys());w.writeheader();w.writerows(export);st.download_button('CSV indir',buf.getvalue(),file_name='review.csv')
 st.divider();st.subheader('Ekip incelemelerini içe aktar')
 st.caption('Yalnız güvendiğiniz ekip üyesinin JSONL veya CSV dışa aktarımını kullanın; dosyadaki inceleyen adı doğrulanamaz. Farklı veya bulunamayan kayıtlar değiştirilmez.')
 upload=st.file_uploader('İnceleme dosyası',type=['jsonl','csv'])
 if upload and st.button('İncelemeleri içe aktar'):
  try:
   text=upload.getvalue().decode('utf-8-sig')
   records=list(csv.DictReader(io.StringIO(text))) if upload.name.lower().endswith('.csv') else [json.loads(line) for line in text.splitlines() if line.strip()]
   st.success('İçe aktarma: '+str(import_reviews(c,records)))
  except (ValueError,TypeError,UnicodeError,csv.Error) as e:st.error(str(e))
elif page=='İlanlar':
 from app.ted_panel import render_live_search
 render_live_search(st,c)
 form=st.selectbox('İlan türü',['all','competition','result']);rows=c.execute('select id,published,form_type,procedure_id from notices '+('where form_type=?' if form!='all' else '')+' limit 100',() if form=='all' else (form,)).fetchall();st.dataframe([dict(r) for r in rows]);st.caption('İlanlar ve şartname kayıtları otomatik eşleştirilmiş değildir.')
elif page=='Şirket ve senaryo':
 st.subheader('Şirket profili ve varsayımsal yatırımlar')
 st.caption('Yalnızca yerelde kayıtlı, insan tarafından incelenmiş veya çıkarılmış gereksinimler kullanılır; her kayıtta inceleme durumu gösterilir.')
 name=st.text_input('Şirket adı');synthetic=st.checkbox('Temsili şirket',value=True);facts=st.text_area('Şirket bilgileri JSON',value='{}',key='growth_facts')
 st.caption('Örnek: {"iso27001_certificate": {"value": true}, "turnover_eur": {"value": 700000, "currency": "EUR"}}')
 if st.button('Şirket profilini kaydet'):
  try:
   profile=json.loads(facts)
   if not name.strip():raise ValueError('Şirket adı gerekli')
   if not isinstance(profile,dict):raise ValueError('Şirket bilgileri JSON nesnesi olmalı')
   c.execute('insert into companies values(?,?,?,?) on conflict(id) do update set name=excluded.name,profile_json=excluded.profile_json,synthetic=excluded.synthetic',(name,name,json.dumps(profile,ensure_ascii=False),int(synthetic)));c.commit();st.success('Profil kaydedildi.')
  except (ValueError,TypeError) as e:st.error(str(e))
 scenario_name=st.text_input('Yatırım senaryosu adı',value='Senaryo 1');changes=st.text_area('Varsayımsal değişiklik JSON',value='{}',key='growth_changes');cost=st.number_input('Varsayımsal yatırım maliyeti',min_value=0.0);currency=st.text_input('Para birimi',value='EUR')
 companies=[dict(r) for r in c.execute('select * from companies order by name,id')]
 if companies:
  company=st.selectbox('Karşılaştırılacak şirket',companies,format_func=lambda x:x['name']+(' (temsili)' if x['synthetic'] else ''))
  if st.button('Senaryoyu kaydet'):
   try:
    change_data=json.loads(changes)
    if not scenario_name.strip():raise ValueError('Senaryo adı gerekli')
    if not isinstance(change_data,dict):raise ValueError('Değişiklik JSON nesnesi olmalı')
    scenario_id=company['id']+':'+scenario_name
    c.execute('insert into scenarios(id,company_id,name,changes_json,cost_amount,cost_currency) values(?,?,?,?,?,?) on conflict(id) do update set changes_json=excluded.changes_json,cost_amount=excluded.cost_amount,cost_currency=excluded.cost_currency',(scenario_id,company['id'],scenario_name,json.dumps(change_data,ensure_ascii=False),cost,currency));c.commit();st.success('Senaryo kaydedildi.')
   except (ValueError,TypeError) as e:st.error(str(e))
  saved=[dict(r) for r in c.execute('select * from scenarios where company_id=? order by name,id',(company['id'],))]
  selected=st.multiselect('Yalnızca bu yatırımları karşılaştır',saved,format_func=lambda x:x['name'],key='growth_selected')
  if st.button('Karşılaştır'):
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
     st.warning(f"Birleşik senaryoda '{conflict['field']}' alanı çakışıyor: {', '.join(conflict['scenario_names'])}. Son senaryonun değeri kullanıldı ({conflict['values'][-1]!r}).")
    st.subheader('Bulgular — incelenen kriterler')
    for label,result in output['results'].items():
     st.markdown('#### '+label)
     st.write('Benzersiz incelenen fırsat (prosedür + lot) sayısı:',result['opportunity_count'])
     st.dataframe([{'prosedür':o['procedure_id'],'lot':o['lot_id'] or 'Genel','karşılandı':o['counts']['satisfied'],'karşılanmadı':o['counts']['not_satisfied'],'bilinmiyor':o['counts']['unknown'],'uygulanamaz':o['counts']['not_applicable'],'tüm incelenen kriterler karşılandı':o['all_examined_satisfied']} for o in result['opportunities']],use_container_width=True)
     details=[]
     baseline_by_key={(o['procedure_id'],o['lot_id'] or ''):o for o in output['results']['Baseline']['opportunities']}
     current_by_key={(o['procedure_id'],o['lot_id'] or ''):o for o in result['opportunities']}
     for key,opportunity in current_by_key.items():
      prior={x['id']:x for x in baseline_by_key[key]['requirements']}
      for criterion in opportunity['requirements']:
       before=prior[criterion['id']]['status']
       if label=='Baseline' or before!=criterion['status'] or criterion['hypothetical']:
        details.append({'prosedür':key[0],'lot':key[1] or 'Genel','gereksinim':criterion['text'],'başlangıç':before if label!='Baseline' else '—','durum':criterion['status'],'varsayımsal':criterion['hypothetical'],'senaryo(lar)':', '.join(criterion['scenario_names']),'belge':criterion['provenance']['document'],'sayfa':criterion['provenance']['page'],'sürüm':criterion['provenance']['version'],'inceleme durumu':criterion['provenance']['review_status']})
     if details:st.dataframe(details,use_container_width=True)
     if label in output['deltas']:
      delta=output['deltas'][label]
      st.write('Tüm incelenen kriterleri karşılamaya geçen fırsatlar:',delta['opportunities_moved_to_all_examined_satisfied'])
      st.write('Yeni karşılanan kriterler:',delta['criteria_newly_met'])
      st.write('Hâlâ karşılanmayan kriterler:',delta['criteria_still_unmet'])
      st.write('Durumu bilinmeyen kriterler:',delta['criteria_still_unknown'])
   except (ValueError,TypeError) as e:st.error(str(e))
 else:st.info('Önce bir şirket profili kaydedin.')
 st.warning('Bu karşılaştırma yalnızca yerel, kaynaklı gereksinim kayıtlarını ve gösterilen inceleme durumlarını kullanır. Bilinmeyen veya eksik bilgiler karşılandı sayılmaz; sonuçlar tam uygunluk ya da kazanma olasılığı değildir.')
elif page=='Şart çıkarma (fine-tuned)':
    from app.extraction_page import render
    render(st)
elif page=='Belge yükle':
 from app.upload_page import render
 render(st,c)
else:
 st.warning('Arama sonuçları insan tarafından incelenmemiş kaynak parçalarıdır.')
 from app.search_cache import get_search
 procedures=[r[0] for r in c.execute('select distinct procedure_id from documents where procedure_id is not null and trim(procedure_id)!=? order by procedure_id',('',)).fetchall()]
 procedure=st.selectbox('Prosedür',['Tümü']+procedures)
 procedure_ids=None if procedure=='Tümü' else [procedure]
 lot_sql='select distinct lot_id from documents where lot_id is not null and trim(lot_id)!=?'
 lot_params=['']
 if procedure_ids:lot_sql+=' and procedure_id=?';lot_params.append(procedure)
 lot_sql+=' order by lot_id'
 lot_options=[r[0] for r in c.execute(lot_sql,lot_params).fetchall()]
 lot_choice=st.selectbox('Lot',['Tümü']+lot_options) if lot_options else 'Tümü'
 lot=None if lot_choice=='Tümü' else lot_choice
 active_scope={'procedure':procedure,'lot':lot_choice}
 st.caption(f"Etkin kapsam: prosedür: {procedure}; lot: {lot_choice}")
 strategy=st.selectbox('Parça stratejisi',['fixed','section'],index=0,format_func=lambda x:'Sabit' if x=='fixed' else 'Bölüm')
 q=st.text_input('Soru');hybrid=st.checkbox('Hibrit arama',True);parent=st.checkbox('Üst bağlam',True);focus=st.checkbox('Kriter ve sayfa odaklı arama',True,disabled=not parent);rerank=st.checkbox('Reranking',False)
 if st.button('Ara') and q:
  from core.generation.scoped_qa import named_comparison_procedures
  comparison = named_comparison_procedures(q, procedure_ids or procedures)
  search_scope = comparison if comparison else procedure_ids
  s=get_search();hits=s.search(q,strategy=strategy,hybrid=hybrid,parent=parent,rerank=rerank,focus=focus,procedure_ids=search_scope,lot=lot);st.session_state['hits']=hits;st.session_state['query']=q;st.session_state['scope_unknown_skipped']=hits.scope_unknown_documents_skipped;st.session_state['rerank_warning']=hits.rerank_warning;st.session_state['active_scope']=active_scope
 if 'hits' in st.session_state:
  st.caption('Etkin kapsam: '+str(st.session_state.get('active_scope',active_scope)))
  skipped=st.session_state.get('scope_unknown_skipped',0)
  if skipped:st.info(f"Kapsam metaverisi bilinmeyen {skipped} belge atlandı.")
  if st.session_state.get('rerank_warning'):st.warning(st.session_state['rerank_warning'])
 if 'hits' in st.session_state:
  hits=st.session_state['hits'];q=st.session_state['query']
  from core.generation.answer import document_names
  names=document_names()
  for h in hits:
   score=h.get('rerank_score')
   if score is None:score=h['retrieval_score']
   st.write('Belge',names.get(h['document_id'],h['document_id'][:12]),'sayfa',h['page'],'skor',round(score,4));st.text(h['context'][:1000])
  st.caption('Arama sonuçları uygunluk kararı değildir.')
  if hits:
   from app.answer_panel import render_answer
   render_answer(st,q,hits,conn=c)
