import sys,pathlib,json,csv,io,subprocess,os,shutil
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import streamlit as st
from database.store import initialize,seed,record_review,import_reviews
from core.decision_engine.validated import assess_requirement
st.set_page_config(page_title='TenderAI',layout='wide');st.title('TenderAI — araştırma prototipi')
c=initialize();seed(c)
page=st.sidebar.radio('Modül',['İnceleme','İlanlar','Şirket ve senaryo','Şart çıkarma (fine-tuned)','Kaynaklı arama'])
if page=='İnceleme':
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
 form=st.selectbox('İlan türü',['all','competition','result']);rows=c.execute('select id,published,form_type,procedure_id from notices '+('where form_type=?' if form!='all' else '')+' limit 100',() if form=='all' else (form,)).fetchall();st.dataframe([dict(r) for r in rows]);st.caption('İlanlar ve şartname kayıtları otomatik eşleştirilmiş değildir.')
elif page=='Şirket ve senaryo':
 name=st.text_input('Şirket adı');scenario_name=st.text_input('Senaryo adı',value='Senaryo 1');cost=st.number_input('Varsayımsal yatırım maliyeti',min_value=0.0);currency=st.text_input('Para birimi',value='EUR');synthetic=st.checkbox('Temsili şirket',value=True);facts=st.text_area('Kanıt JSON',value='{}');changes=st.text_area('Senaryo değişikliği JSON',value='{}')
 if st.button('Kaydet ve seçili kriterleri karşılaştır'):
  try:
   f=json.loads(facts);g=json.loads(changes)
   if not name.strip():raise ValueError('Şirket adı gerekli')
   c.execute('insert into companies values(?,?,?,?) on conflict(id) do update set name=excluded.name,profile_json=excluded.profile_json,synthetic=excluded.synthetic',(name,name,json.dumps(f),int(synthetic)));c.execute('insert into scenarios(id,company_id,name,changes_json,cost_amount,cost_currency) values(?,?,?,?,?,?) on conflict(id) do update set changes_json=excluded.changes_json,cost_amount=excluded.cost_amount,cost_currency=excluded.cost_currency',(name+':'+scenario_name,name,scenario_name,json.dumps(g),cost,currency));c.commit()
   for r in c.execute('select * from requirements'):
    expr=json.loads(r['expression_json']) if r['expression_json'] else None
    if expr:
     req=dict(r);req['expression']=expr
     st.write(r['id'],'mevcut:',assess_requirement(req,f),'senaryo:',assess_requirement(req,{**f,**g}))
  except (ValueError,TypeError) as e:st.error(str(e))
 st.warning('Kısmi ve onay bekleyen kriterler; sonuç ihale uygunluğu değildir.')
elif page=='Şart çıkarma (fine-tuned)':
    from app.extraction_page import render
    render(st)
else:
 st.warning('Arama sonuçları insan tarafından incelenmemiş kaynak parçalarıdır.')
 q=st.text_input('Soru');hybrid=st.checkbox('Hibrit arama',True);parent=st.checkbox('Üst bağlam',True);rerank=st.checkbox('Reranking',True)
 if st.button('Ara') and q:
  from core.retrieval.search import Search
  s=Search();st.session_state['hits']=s.search(q,hybrid=hybrid,parent=parent,rerank=rerank);st.session_state['query']=q
 if st.session_state.get('hits'):
  hits=st.session_state['hits'];q=st.session_state['query']
  for h in hits:st.write('Belge',h['document_id'],'sayfa',h['page'],'skor',h.get('rerank_score',h['retrieval_score']));st.text(h['context'][:1000])
  st.caption('Üretici model entegrasyonu henüz arayüzde yok; arama cevabı uygunluk kararı değildir.')
  if hits and st.checkbox('Bu kaynaklardan üretici yanıt oluştur'):
   prompt=(ROOT/'prompts/advanced.txt').read_text()+'\nQuestion: '+q+'\nEvidence:\n'+'\n'.join(f"[document {h['document_id']} page {h['page']}] {h['context'][:1500]}" for h in hits[:3])
   env=dict(os.environ);env['HF_HOME']=str(ROOT/'verification_phase2/model/cache')
   try:
    generator=shutil.which('mlx_lm.generate')
    if not generator:raise OSError('MLX bulunamadı. Apple Silicon üzerinde aktif ortamda pip install mlx-lm çalıştırın; Windows CUDA jenerasyonu henüz desteklenmiyor.')
    out=subprocess.run([generator,'--model','mlx-community/Qwen2.5-1.5B-Instruct-4bit','--max-tokens','200','--prompt',prompt],capture_output=True,text=True,timeout=120,env=env,check=True)
    st.code(out.stdout);st.warning('Kaynak referanslarını doğrulayın; model çıktısı otomatik olarak doğrulanmış değildir.')
   except (subprocess.SubprocessError,OSError) as exc:st.error(str(exc))
