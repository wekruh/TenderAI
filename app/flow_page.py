"""Guided company-to-tender workflow for the Streamlit prototype."""
import json

from core.growth.compare import compare_growth
from core.decision_engine.validated import assess_requirement


def _requirements(conn, procedure_id):
    rows = conn.execute(
        """select r.*,d.source_url,d.version from requirements r
           left join documents d on d.id=r.document_id
           where r.procedure_id=? order by coalesce(r.lot_id,''),r.id""",
        (procedure_id,),
    ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        try:
            item['expression'] = json.loads(item.get('expression_json') or '')
        except (ValueError, TypeError):
            item['expression'] = None
        item['document_name'] = item.get('source_url') or item.get('document_id')
        items.append(item)
    return items


def _notice_text(row):
    return row['label']


def _procedure_options(conn, query):
    procedures = [dict(r) for r in conn.execute(
        """select p.id,p.title,p.country,
                  (select count(*) from documents d where d.procedure_id=p.id) document_count,
                  (select count(*) from requirements r where r.procedure_id=p.id) requirement_count
           from procedures p
           where exists(select 1 from documents d where d.procedure_id=p.id)
              or exists(select 1 from requirements r where r.procedure_id=p.id)
           order by p.id""").fetchall()]
    by_id = {p['id']: {**p, 'priority': True} for p in procedures}
    notices = [dict(r) for r in conn.execute(
        """select n.*,p.title,p.country from notices n
           left join procedures p on p.id=n.procedure_id
           order by n.published desc,n.id""").fetchall()]
    for notice in notices:
        try: notice_raw = json.loads(notice.get('raw_json') or '{}')
        except (ValueError, TypeError): notice_raw = {}
        notice['notice_title'] = notice_raw.get('title')
        pid = notice.get('procedure_id')
        if not pid:
            # Keep notices without a known procedure selectable.
            pid = '__notice__:' + notice['id']
        option = by_id.setdefault(pid, {'id': pid, 'title': notice.get('title'), 'country': notice.get('country'),
                                        'document_count': 0, 'requirement_count': 0, 'priority': False})
        option.setdefault('notices', []).append(notice)
    options = list(by_id.values())
    options.sort(key=lambda p: (not p['priority'], p['id']))
    for option in options:
        ns = option.get('notices', [])
        option['notice'] = ns[0] if ns else None
        title = option.get('title') or (option.get('notice') or {}).get('notice_title') or 'başlık yok'
        if option['priority']:
            option['label'] = f"Belgeli ve şartlı ihaleler · {option['id']} · {title} · {option['document_count']} belge · {option['requirement_count']} şart"
        elif option['notice']:
            n = option['notice']
            option['label'] = f"TED ilanı · {option['id']} · {title} · {n.get('published') or 'tarih yok'} · {n.get('form_type') or 'tür yok'}"
        else:
            option['label'] = f"{option['id']} · {title}"
        searchable = [option['id'], title, option.get('country')]
        for n in ns:
            searchable.extend(n.get(k) for k in ('id','procedure_id','published','form_type','source_url','raw_json','notice_title'))
        option['_search'] = ' '.join(str(x or '') for x in searchable).lower()
    return [p for p in options if not query or query in p['_search']], len(notices)


def render(st, conn):
    st.header('Akış')
    st.caption('Şirket profilinden incelenen şartlara, senaryolara ve kaynaklı sorulara tek akışta ilerleyin.')
    company_tab, notice_tab, requirements_tab, scenario_tab, question_tab = st.tabs(
        ['1. Şirket', '2. İlan', '3. Şartlar', '4. Senaryo', '5. Soru']
    )

    with company_tab:
        st.subheader('Şirket profili')
        companies = [dict(r) for r in conn.execute('select * from companies order by name,id')]
        options = [{'id': '__new__', 'name': 'Yeni şirket', 'profile_json': '{}', 'synthetic': 1}, *companies]
        selected = st.selectbox('Profil seçin veya oluşturun', options,
                                format_func=lambda x: x['name'] if x['id'] == '__new__' else x['name'] + (' (temsili)' if x['synthetic'] else ''),
                                key='flow_company')
        default_name = '' if selected['id'] == '__new__' else selected['name']
        default_facts = selected['profile_json'] if selected['id'] != '__new__' else '{}'
        name = st.text_input('Şirket adı', value=default_name, key=f"flow_name_{selected['id']}")
        synthetic = st.checkbox('Temsili şirket', value=bool(selected['synthetic']), key=f"flow_synthetic_{selected['id']}")
        facts = st.text_area('Şirket bilgileri JSON', value=default_facts, key=f"flow_facts_{selected['id']}")
        st.caption('Örnek: {"iso27001_certificate": {"value": true}, "turnover_eur": {"value": 700000, "currency": "EUR"}}')
        if st.button('Profil kaydet', key='flow_save_company'):
            try:
                profile = json.loads(facts)
                if not name.strip():
                    raise ValueError('Şirket adı gerekli')
                if not isinstance(profile, dict):
                    raise ValueError('Şirket bilgileri JSON nesnesi olmalı')
                ident = selected['id'] if selected['id'] != '__new__' else name.strip()
                conn.execute('insert into companies(id,name,profile_json,synthetic) values(?,?,?,?) on conflict(id) do update set name=excluded.name,profile_json=excluded.profile_json,synthetic=excluded.synthetic',
                             (ident, name.strip(), json.dumps(profile, ensure_ascii=False), int(synthetic)))
                conn.commit()
                st.session_state['flow_company_id'] = ident
                st.success('Profil kaydedildi.')
                st.rerun()
            except (ValueError, TypeError) as exc:
                st.error(str(exc))
        if selected['id'] != '__new__':
            st.session_state['flow_company_id'] = selected['id']

    with notice_tab:
        st.subheader('Prosedür seçin')
        query = st.text_input('İlanlarda ara', key='flow_notice_filter').strip().lower()
        filtered, notice_total = _procedure_options(conn, query)
        st.caption(f'{notice_total} TED ilanı · {len(filtered)} / {len(_procedure_options(conn, "")[0])} prosedür gösteriliyor.')
        page_size = 25
        pages = max(1, (len(filtered) + page_size - 1) // page_size)
        if int(st.session_state.get('flow_notice_page', 1)) > pages:
            st.session_state['flow_notice_page'] = 1
        page_num = st.number_input('Sayfa', 1, pages, 1, key='flow_notice_page')
        shown = filtered[(int(page_num)-1)*page_size:int(page_num)*page_size]
        if not shown:
            st.info('Bu filtreyle prosedür bulunamadı.')
            st.session_state.pop('flow_procedure_id', None)
        else:
            prior = st.session_state.get('flow_procedure_id')
            default_index = next((i for i, row in enumerate(shown) if row['id'] == prior), 0)
            procedure = st.selectbox('Prosedür seçin', shown, index=default_index, format_func=_notice_text, key='flow_notice_choice')
            previous_procedure = st.session_state.get('flow_procedure_id')
            if previous_procedure != procedure['id']:
                st.session_state.pop('flow_hits', None)
                st.session_state.pop('flow_hits_query', None)
                st.session_state.pop('flow_scope_skipped', None)
            st.session_state['flow_procedure_id'] = procedure['id']
            notice = procedure.get('notice')
            if notice:
                try: raw = json.loads(notice.get('raw_json') or '{}')
                except (ValueError, TypeError): raw = {}
                fields = {k: raw.get(k) for k in ('publication-number','publication-date','form-type','procedure-identifier','title','buyer-name','buyer-country','tender-value','currency','estimated-value','deadline-date') if raw.get(k) is not None}
                st.json(fields or {'ilan_id': notice['id'], 'prosedür': procedure['id']})
            else:
                st.json({'prosedür': procedure['id'], 'başlık': procedure.get('title'), 'ülke': procedure.get('country')})
            documents = [dict(r) for r in conn.execute('select id,source_url,pages,version,verification_status,lot_id from documents where procedure_id=? order by id', (procedure['id'],)).fetchall()]
            if documents:
                st.dataframe([{'belge': d['id'], 'kaynak URL': d['source_url'], 'sayfa sayısı': d['pages'], 'sürüm': d['version'], 'durum': d['verification_status'], 'lot': d['lot_id']} for d in documents], use_container_width=True)
            else:
                st.info('Bu prosedüre bağlı belge veya şart bağlantısı yok.')

    procedure_id = st.session_state.get('flow_procedure_id')
    company_id = st.session_state.get('flow_company_id')
    profile = {}
    company = conn.execute('select * from companies where id=?', (company_id,)).fetchone() if company_id else None
    if company:
        try: profile = json.loads(company['profile_json'])
        except (ValueError, TypeError): profile = {}

    with requirements_tab:
        st.subheader('İncelenen şartlar')
        if not procedure_id:
            st.info('Önce İlan adımında bir prosedür seçin.')
        else:
            reqs = _requirements(conn, procedure_id)
            if not reqs:
                st.info("Bu prosedür için yapılandırılmış şart yok. Aday şartların insan incelemesi için 'İnceleme' sayfasına gidin.")
            else:
                evaluated = []
                for req in reqs:
                    result = assess_requirement(req, profile)
                    evaluated.append({'şart': req['original_text'], 'durum': result['status'], 'neden': result['reason'], 'belge': req.get('source_url') or req.get('document_id') or 'bilinmiyor', 'sayfa': req.get('page') or 'bilinmiyor', 'inceleme durumu': req.get('verification_status') or 'bilinmiyor'})
                st.dataframe(evaluated, use_container_width=True)
                st.caption('Eksik kaynak, ifade veya şirket bilgisi sonucu bilinmiyor olarak kalır; bilinmeyen şart karşılandı gösterilmez.')

    with scenario_tab:
        st.subheader('Yatırım senaryosu')
        if not company:
            st.info('Önce Şirket adımında bir profil kaydedin.')
        else:
            scenario_name = st.text_input('Senaryo adı', 'Senaryo 1', key='flow_scenario_name')
            changes_text = st.text_area('Varsayımsal değişiklik JSON', '{}', key='flow_scenario_changes')
            cost = st.number_input('Varsayımsal yatırım maliyeti', min_value=0.0, key='flow_scenario_cost')
            currency = st.text_input('Para birimi', 'EUR', key='flow_scenario_currency')
            if st.button('Senaryoyu kaydet', key='flow_save_scenario'):
                try:
                    changes = json.loads(changes_text)
                    if not scenario_name.strip() or not isinstance(changes, dict): raise ValueError('Ad gerekli ve değişiklikler JSON nesnesi olmalı')
                    ident = company['id'] + ':' + scenario_name.strip()
                    conn.execute('insert into scenarios(id,company_id,name,changes_json,cost_amount,cost_currency) values(?,?,?,?,?,?) on conflict(id) do update set changes_json=excluded.changes_json,cost_amount=excluded.cost_amount,cost_currency=excluded.cost_currency', (ident, company['id'], scenario_name.strip(), json.dumps(changes, ensure_ascii=False), cost, currency))
                    conn.commit(); st.success('Senaryo kaydedildi.'); st.rerun()
                except (ValueError, TypeError) as exc: st.error(str(exc))
            saved = [dict(r) for r in conn.execute('select * from scenarios where company_id=? order by name,id', (company['id'],))]
            selected_scenarios = st.multiselect('Karşılaştırılacak senaryolar', saved, format_func=lambda x:x['name'], key='flow_selected_scenarios')
            if st.button('Karşılaştır senaryoları', key='flow_compare'):
                try:
                    rows = conn.execute('select r.*,d.source_url,d.version from requirements r left join documents d on d.id=r.document_id').fetchall()
                    requirements = []
                    for row in rows:
                        item = dict(row)
                        try: item['expression'] = json.loads(item.get('expression_json') or '')
                        except (ValueError, TypeError): item['expression'] = None
                        item['document_name'] = item.get('source_url') or item.get('document_id')
                        requirements.append(item)
                    scenarios = [{'id': item['id'], 'name': item['name'], 'changes': json.loads(item['changes_json'])} for item in selected_scenarios]
                    output = compare_growth(requirements, profile, scenarios)
                    selected_requirements = [item for item in requirements if item.get('procedure_id') == procedure_id]
                    st.session_state['flow_growth_outputs'] = {
                        'Seçilen prosedür': compare_growth(selected_requirements, profile, scenarios),
                        'Tüm incelenen prosedürler': output,
                    }
                    st.session_state['flow_growth_scenario_names'] = [x['name'] for x in selected_scenarios]
                except (ValueError, TypeError) as exc: st.error(str(exc))
            outputs = st.session_state.get('flow_growth_outputs')
            if outputs:
                for scope_label, output in outputs.items():
                    st.markdown('### ' + scope_label)
                    for label, result in output['results'].items():
                        st.markdown('#### ' + label)
                        st.write('İncelenen prosedür + lot sayısı:', result['opportunity_count'])
                        st.dataframe([{'prosedür': op['procedure_id'], 'lot': op['lot_id'] or 'Genel', **op['counts']} for op in result['opportunities']], use_container_width=True)
                        if label in output['deltas']:
                            delta = output['deltas'][label]
                            st.write('Yeni karşılanan şartlar:', len(delta['criteria_newly_met']), '· Hâlâ karşılanmayan:', len(delta['criteria_still_unmet']), '· Bilinmeyen:', len(delta['criteria_still_unknown']))
                        for op in result['opportunities']:
                            for item in op['requirements']:
                                if item['hypothetical']: st.caption(f"Varsayımsal bilgi: {item['text']} — {', '.join(item['scenario_names'])}")
                    conflicts = output['results'].get('Combined scenario', {}).get('conflicts', [])
                    for conflict in conflicts: st.warning(f"Birleşik senaryoda {conflict['field']} alanı çakışıyor: {', '.join(conflict['scenario_names'])}. Son senaryonun değeri kullanıldı.")
                    st.warning('Senaryo değerleri varsayımsaldır; sonuçlar yalnızca incelenen şartlara dayanır.')
    with question_tab:
        st.subheader('Prosedüre bağlı kaynaklı soru')
        question = st.text_input('Sorunuz', key='flow_question')
        strategy = st.selectbox('Parça stratejisi', ['fixed','section'], format_func=lambda x:'Sabit' if x=='fixed' else 'Bölüm', key='flow_strategy')
        hybrid = st.checkbox('Hibrit arama', True, key='flow_hybrid')
        parent = st.checkbox('Üst sayfa bağlamı', True, key='flow_parent')
        rerank = st.checkbox('Yeniden sıralama', True, key='flow_rerank')
        if st.button('Kaynakları ara', key='flow_search'):
            if not procedure_id:
                st.error('Önce İlan adımında bir prosedür seçin.')
            elif not question.strip(): st.error('Bir soru yazın.')
            else:
                try:
                    from app.search_cache import get_search
                    hits = get_search().search(question, strategy=strategy, hybrid=hybrid, parent=parent, rerank=rerank, procedure_ids=[procedure_id])
                    st.session_state['flow_hits'] = hits
                    st.session_state['flow_hits_query'] = question
                    st.session_state['flow_scope_skipped'] = getattr(hits, 'scope_unknown_documents_skipped', 0)
                except (ImportError, OSError, RuntimeError) as exc: st.error(f'Arama kullanılamıyor: {exc}')
        hits = st.session_state.get('flow_hits', [])
        skipped = st.session_state.get('flow_scope_skipped', 0)
        if skipped: st.info(f'Kapsam metaverisi bilinmeyen {skipped} belge atlandı.')
        if hits:
            from core.generation.answer import document_names
            names = document_names()
            for hit in hits:
                doc = hit.get('document_name') or names.get(hit['document_id'], hit['document_id'][:12])
                st.write(f"Belge: {doc} · sayfa {hit['page']}")
                st.text(hit.get('context') or hit.get('text') or '')
            st.caption('Kaynaklar seçilen prosedür kapsamındaki arama sonuçlarıdır; şart kararı değildir.')
            try:
                from core.models.local_model import DEFAULT_ADAPTER, DEFAULT_BASE
                from app.model_cache import get_model
                available = True
            except ImportError:
                available = False
            if not available:
                st.info('Yerel model bağımlılıkları yok; yalnızca kaynaklar gösteriliyor.')
            else:
                generate = st.checkbox('Bu kaynaklardan yanıt üret', key='flow_generate_answer')
                if not generate:
                    st.caption('Yanıt üretimi isteğe bağlıdır; model yalnızca üretim düğmesine tıklanınca yüklenir.')
                else:
                    prompt = st.radio('Prompt', ['advanced','baseline'], format_func=lambda value: {'advanced':'Gelişmiş (atıf ve belirsizlik)', 'baseline':'Temel'}[value], key='flow_prompt')
                    if st.button('Yanıt üret', key='flow_generate'):
                        try:
                            model = get_model(DEFAULT_BASE, DEFAULT_ADAPTER)
                            from core.generation.answer import generate_answer
                            result = generate_answer(model, st.session_state.get('flow_hits_query', question), hits[:5], prompt)
                            if result.get('unsupported'):
                                st.warning('Kaynaklarda doğrulanamadı. Model çıktısı yanıt olarak gösterilmiyor.')
                            if result.get('insufficient'):
                                st.info('Yetersiz kanıt')
                            if not result.get('unsupported') and not result.get('insufficient'):
                                st.subheader('Yanıt'); st.write(result['answer'] or '(boş)')
                            if result['uncertainty']: st.caption('Belirsizlik: ' + result['uncertainty'])
                            if result['valid_citations']: st.success('Kaynakla eşleşen atıflar: ' + ', '.join(f'{d} s.{p}' for d,p in result['valid_citations']))
                            if result['invalid_citations']: st.error('Getirilen kaynaklarla eşleşmeyen atıflar: ' + ', '.join(f'{d or "?"} s.{p}' for d,p in result['invalid_citations']))
                            st.warning('Model yanıtı otomatik doğrulanmış değildir; kaynakları kontrol edin.')
                        except (ImportError, OSError) as exc: st.error(f'Yerel model yüklenemedi: {exc}')
        elif st.session_state.get('flow_hits_query'):
            st.info('Bu prosedür kapsamında kaynak bulunamadı.')
