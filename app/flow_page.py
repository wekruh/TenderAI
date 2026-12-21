"""Guided company-to-tender workflow for the Streamlit prototype."""
import json

from core.growth.compare import compare_growth
from core.decision_engine.validated import assess_requirement
from core.decision_engine.source_groups import group_source_rows
from app.flow_ui import (CURRENCIES, describe_expression, facts_from_form, form_defaults, is_draft, preview_label,
                         reason_label, review_label, scenario_rows, status_label)


def _requirements(conn, procedure_id):
    rows = conn.execute(
        """select r.*,d.source_url,d.version,d.procedure_id as document_procedure_id,d.lot_id as document_lot_id from requirements r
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
    return group_source_rows(items)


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


def _fact_inputs(st, defaults, key, help_suffix=''):
    """Common company facts as form fields; returns the values (None = empty)."""
    c1, c2, c3 = st.columns([2, 2, 1])
    values = {}
    values['turnover_average'] = c1.number_input('Ortalama yıllık ciro (son 2 yıl)', min_value=0.0, step=10000.0, format='%.0f',
                                                 value=defaults.get('turnover_average'), key=f'{key}_tavg', help='Boş bırakılırsa bilinmiyor sayılır.' + help_suffix)
    values['turnover_latest_year'] = c2.number_input('Son yıl cirosu', min_value=0.0, step=10000.0, format='%.0f',
                                                     value=defaults.get('turnover_latest_year'), key=f'{key}_tlast', help='Boş bırakılırsa bilinmiyor sayılır.' + help_suffix)
    currency = defaults.get('currency') or 'EUR'
    options = list(CURRENCIES) + ([currency] if currency not in CURRENCIES else [])
    values['currency'] = c3.selectbox('Para birimi', options, index=options.index(currency), key=f'{key}_cur')
    c4, c5, c6 = st.columns([2, 1, 1])
    values['certifications'] = c4.text_input('Sertifikalar (virgülle)', value=defaults.get('certifications') or '', key=f'{key}_certs',
                                             placeholder='ISO 27001, ISO 9001')
    values['similar_projects'] = c5.number_input('Benzer proje sayısı', min_value=0, step=1, value=defaults.get('similar_projects'), key=f'{key}_proj')
    values['staff_count'] = c6.number_input('Personel sayısı', min_value=0, step=1, value=defaults.get('staff_count'), key=f'{key}_staff')
    return values


def _parse_json_object(text, what):
    value = json.loads(text or '{}')
    if not isinstance(value, dict):
        raise ValueError(f'{what} JSON nesnesi olmalı')
    return value


def render(st, conn):
    st.header('Akış')
    st.caption('Şirket profilinden incelenen şartlara, senaryolara ve kaynaklı sorulara tek akışta ilerleyin. '
               'Sonuçlar yalnızca incelenen şartları anlatır; uygunluk ya da kazanma olasılığı değildir.')
    company_tab, notice_tab, requirements_tab, scenario_tab, question_tab = st.tabs(
        ['1. Şirket', '2. İlan', '3. Şartlar', '4. Senaryo', '5. Soru']
    )

    with company_tab:
        st.subheader('Şirket profili')
        st.caption('Şirketin bildiği bilgileri girin. Boş bırakılan bilgi, ilgili şartta "Bilinmiyor" sonucunu verir; asla karşılandı sayılmaz.')
        companies = [dict(r) for r in conn.execute('select * from companies order by name,id')]
        options = [{'id': '__new__', 'name': 'Yeni şirket', 'profile_json': '{}', 'synthetic': 1}, *companies]
        selected = st.selectbox('Profil seçin veya oluşturun', options,
                                format_func=lambda x: x['name'] if x['id'] == '__new__' else x['name'] + (' (temsili)' if x['synthetic'] else ''),
                                key='flow_company')
        default_name = '' if selected['id'] == '__new__' else selected['name']
        default_facts = selected['profile_json'] if selected['id'] != '__new__' else '{}'
        try: saved_facts = json.loads(default_facts)
        except (ValueError, TypeError): saved_facts = {}
        name = st.text_input('Şirket adı', value=default_name, key=f"flow_name_{selected['id']}")
        synthetic = st.checkbox('Temsili şirket (gerçek şirket verisi değil)', value=bool(selected['synthetic']), key=f"flow_synthetic_{selected['id']}")
        defaults = form_defaults(saved_facts if isinstance(saved_facts, dict) else {})
        form_values = _fact_inputs(st, defaults, f"flow_form_{selected['id']}")
        with st.expander('Gelişmiş: tüm bilgileri JSON olarak düzenle'):
            facts = st.text_area('Şirket bilgileri JSON', value=default_facts, key=f"flow_facts_{selected['id']}")
            st.caption('Formda olmayan bilgiler (ör. dil seviyesi, GDPR uyumu) buradan girilir. Örnek: '
                       '{"gdpr_compliance": {"value": true}, "turnover_average": {"value": 700000, "currency": "EUR"}}. '
                       'Formda değiştirilen alanlar JSON değerinin üstüne yazılır.')
        if st.button('Profil kaydet', key='flow_save_company', type='primary'):
            try:
                profile = facts_from_form(_parse_json_object(facts, 'Şirket bilgileri'), form_values, defaults)
                if not name.strip():
                    raise ValueError('Şirket adı gerekli')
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
        st.caption('Belgesi ve şartı olan ihaleler listenin başında. TED ilan numarası, ihale kodu ya da başlıkla arayabilirsiniz.')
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
            raw = {}
            if notice:
                try: raw = json.loads(notice.get('raw_json') or '{}')
                except (ValueError, TypeError): raw = {}
            with st.container(border=True):
                title = procedure.get('title') or raw.get('title') or 'Başlık yok'
                st.markdown(f"**{title}**")
                st.caption(f"Prosedür: {procedure['id'] if not str(procedure['id']).startswith('__notice__') else 'bilinmiyor'}")
                m1, m2, m3 = st.columns(3)
                m1.metric('Belge', procedure.get('document_count') or 0)
                m2.metric('Yapılandırılmış şart', procedure.get('requirement_count') or 0)
                m3.metric('Ülke', procedure.get('country') or raw.get('buyer-country') or '—')
                details = {'TED ilanı': raw.get('publication-number') or (notice or {}).get('id'),
                           'Yayın tarihi': raw.get('publication-date') or (notice or {}).get('published'),
                           'İlan türü': raw.get('form-type') or (notice or {}).get('form_type'),
                           'Alıcı': raw.get('buyer-name'), 'Son teslim': raw.get('deadline-date'),
                           'Tahmini değer': ' '.join(str(x) for x in (raw.get('estimated-value') or raw.get('tender-value'), raw.get('currency')) if x)}
                lines = [f'{k}: {v}' for k, v in details.items() if v]
                if lines:
                    st.caption(' · '.join(lines))
            documents = [dict(r) for r in conn.execute('select id,source_url,pages,version,verification_status,lot_id from documents where procedure_id=? order by id', (procedure['id'],)).fetchall()]
            if documents:
                dash = lambda v: '—' if v in (None, '') else v
                st.dataframe([{'kaynak URL': d['source_url'], 'sayfa sayısı': dash(d['pages']), 'sürüm': dash(d['version']), 'durum': review_label(d['verification_status']), 'lot': dash(d['lot_id']), 'belge': d['id']} for d in documents],
                             width='stretch', hide_index=True)
            else:
                st.info('Bu prosedüre bağlı belge veya şart bağlantısı yok.')

    procedure_id = st.session_state.get('flow_procedure_id')
    company_id = st.session_state.get('flow_company_id')
    profile = {}
    company = conn.execute('select * from companies where id=?', (company_id,)).fetchone() if company_id else None
    if company:
        try: profile = json.loads(company['profile_json'])
        except (ValueError, TypeError): profile = {}

    context_signature = json.dumps([company_id, procedure_id, profile], sort_keys=True, ensure_ascii=False)
    if st.session_state.get('flow_growth_context') != context_signature:
        st.session_state.pop('flow_growth_outputs', None)
        st.session_state['flow_growth_context'] = context_signature

    with requirements_tab:
        st.subheader('İncelenen şartlar')
        st.caption('Her şart, seçilen şirketin bilgileriyle deterministik karar motorunda karşılaştırılır. Dil modeli karar vermez.')
        if not procedure_id:
            st.info('Önce İlan adımında bir prosedür seçin.')
        else:
            if company:
                st.caption(f"Şirket: {company['name']}" + (' (temsili)' if company['synthetic'] else ''))
            else:
                st.warning('Şirket profili seçilmedi; tüm şartlar "Bilinmiyor" görünür.')
            reqs = _requirements(conn, procedure_id)
            if not reqs:
                st.info("Bu prosedür için yapılandırılmış şart yok. Aday şartların insan incelemesi için 'İnceleme' sayfasına gidin.")
            else:
                evaluated = []
                for req in reqs:
                    result = assess_requirement(req, profile)
                    evaluated.append((req, result))
                counts = {s: sum(1 for _, r in evaluated if r['status'] == s) for s in ('satisfied', 'not_satisfied', 'unknown')}
                c1, c2, c3 = st.columns(3)
                c1.metric(status_label('satisfied'), counts['satisfied'])
                c2.metric(status_label('not_satisfied'), counts['not_satisfied'])
                c3.metric(status_label('unknown'), counts['unknown'])
                drafts = sum(1 for req, _ in evaluated if is_draft(req.get('verification_status')))
                if drafts:
                    st.warning(f'{drafts} / {len(evaluated)} şart insan onayından geçmedi (taslak). Bu şartlardaki sonuçlar geçicidir.')
                st.dataframe([{'şart': req['original_text'], 'durum': status_label(r['status']), 'sayfa': req.get('page') or 'bilinmiyor',
                               'inceleme': review_label(req.get('verification_status'))} for req, r in evaluated],
                             width='stretch', hide_index=True,
                             column_config={'şart': st.column_config.TextColumn('şart', width='large')})
                st.markdown('**Ayrıntılar**')
                for req, result in evaluated:
                    text = req['original_text'] or ''
                    short = text if len(text) <= 90 else text[:87] + '…'
                    with st.expander(f"{status_label(result['status'])} · {short}"):
                        st.markdown(f"> {text}")
                        doc = req.get('source_url') or req.get('document_id') or 'bilinmiyor'
                        st.caption(f"Kaynak: {doc} · sayfa {req.get('page') or 'bilinmiyor'} · {review_label(req.get('verification_status'))}")
                        if req.get('source_row_ids'):
                            st.caption('Aynı kaynağa bağlı kayıtlar: ' + ', '.join(req['source_row_ids']))
                        if req.get('source_variants'):
                            for variant in req['source_variants']:
                                st.caption(str(variant.get('id')) + ' · ' + review_label(variant.get('verification_status')))
                                st.write(describe_expression(variant.get('expression')))
                        if req.get('source_proposal'):
                            proposal = req['source_proposal']
                            st.markdown('**Teknik düzeltme önerisi · insan incelemesi bekliyor**')
                            st.write(proposal['note'])
                            st.json(proposal['expression'])
                        if result.get('preview_status'):
                            label = 'Teknik öneri hesabı: ' if req.get('source_proposal') else 'Taslak ifadenin hesabı: '
                            st.caption(label + preview_label(result['preview_status']) +
                                       ' · Kaynak koşullarının tamamı doğrulanmadı.')
                        st.write('Koşul: ' + describe_expression(req.get('expression')))
                        st.write(reason_label(result, req, profile))
                st.caption('Eksik kaynak, ifade veya şirket bilgisi sonucu bilinmiyor olarak kalır; bilinmeyen şart karşılandı gösterilmez.')

    with scenario_tab:
        st.subheader('Yatırım senaryosu')
        st.caption('Varsayımsal bir değişikliğin (ör. ciro artışı, yeni sertifika) hangi incelenen şartların durumunu değiştirdiğini görün.')
        if not company:
            st.info('Önce Şirket adımında bir profil kaydedin.')
        else:
            scenario_name = st.text_input('Senaryo adı', 'Senaryo 1', key='flow_scenario_name')
            st.markdown('Değişecek bilgiler (yalnız doldurulan alanlar değişir):')
            empty = {'currency': form_defaults(profile).get('currency', 'EUR')}
            scenario_values = _fact_inputs(st, empty, 'flow_scenario_form')
            with st.expander('Gelişmiş: değişiklikleri JSON olarak gir'):
                changes_text = st.text_area('Varsayımsal değişiklik JSON', '{}', key='flow_scenario_changes')
            c1, c2 = st.columns([2, 1])
            cost = c1.number_input('Varsayımsal yatırım maliyeti', min_value=0.0, key='flow_scenario_cost')
            currency = c2.text_input('Maliyet para birimi', 'EUR', key='flow_scenario_currency')
            if st.button('Senaryoyu kaydet', key='flow_save_scenario'):
                try:
                    changes = facts_from_form(_parse_json_object(changes_text, 'Değişiklikler'), scenario_values, empty)
                    if not scenario_name.strip(): raise ValueError('Senaryo adı gerekli')
                    if not changes: raise ValueError('En az bir değişiklik girin')
                    ident = company['id'] + ':' + scenario_name.strip()
                    conn.execute('insert into scenarios(id,company_id,name,changes_json,cost_amount,cost_currency) values(?,?,?,?,?,?) on conflict(id) do update set changes_json=excluded.changes_json,cost_amount=excluded.cost_amount,cost_currency=excluded.cost_currency', (ident, company['id'], scenario_name.strip(), json.dumps(changes, ensure_ascii=False), cost, currency))
                    conn.commit(); st.success('Senaryo kaydedildi.'); st.rerun()
                except (ValueError, TypeError) as exc: st.error(str(exc))
            saved = [dict(r) for r in conn.execute('select * from scenarios where company_id=? order by name,id', (company['id'],))]
            selected_scenarios = st.multiselect('Karşılaştırılacak senaryolar', saved, format_func=lambda x:x['name'], key='flow_selected_scenarios')
            selection_signature = json.dumps([(x['id'], x['changes_json']) for x in selected_scenarios], ensure_ascii=False)
            if st.session_state.get('flow_growth_selection') != selection_signature:
                st.session_state.pop('flow_growth_outputs', None)
                st.session_state['flow_growth_selection'] = selection_signature
            if st.button('Karşılaştır senaryoları', key='flow_compare', type='primary'):
                try:
                    rows = conn.execute('select r.*,d.source_url,d.version,d.procedure_id as document_procedure_id,d.lot_id as document_lot_id from requirements r left join documents d on d.id=r.document_id').fetchall()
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
                st.warning('Senaryo değerleri varsayımsaldır; sonuçlar yalnızca incelenen şartlara dayanır.')
                for scope_label, output in outputs.items():
                    container = st.container() if scope_label == 'Seçilen prosedür' else st.expander(scope_label + ' (ayrıntı)')
                    with container:
                        st.markdown('### ' + scope_label)
                        rows = scenario_rows(output)
                        if rows:
                            st.dataframe(rows, width='stretch', hide_index=True,
                                         column_config={'şart': st.column_config.TextColumn('şart', width='large')})
                        single = len(output['results']) <= 3  # Baseline + one scenario + its identical combination
                        for label, result in output['results'].items():
                            if single and label == 'Combined scenario':
                                continue
                            title = {'Baseline': 'Mevcut durum (Baseline)', 'Combined scenario': 'Birleşik senaryo (Combined scenario)'}.get(label, label)
                            counts = {}
                            for op in result['opportunities']:
                                for state, n in op['counts'].items(): counts[state] = counts.get(state, 0) + n
                            line = ' · '.join(f"{status_label(s)}: {counts.get(s, 0)}" for s in ('satisfied', 'not_satisfied', 'unknown'))
                            st.markdown(f'#### {title}')
                            st.caption(f"{result['opportunity_count']} prosedür/lot · {line}")
                            if label in output['deltas']:
                                delta = output['deltas'][label]
                                st.markdown(f"**Yeni karşılanan şartlar:** {len(delta['criteria_newly_met'])} · **Hâlâ karşılanmayan:** {len(delta['criteria_still_unmet'])} · **Bilinmeyen:** {len(delta['criteria_still_unknown'])}")
                        conflicts = output['results'].get('Combined scenario', {}).get('conflicts', [])
                        for conflict in conflicts: st.warning(f"Birleşik senaryoda {conflict['field']} alanı çakışıyor: {', '.join(conflict['scenario_names'])}. Çakışan değer bilinmiyor olarak değerlendirildi.")
    with question_tab:
        st.subheader('Prosedüre bağlı kaynaklı soru')
        st.caption('Arama yalnız seçilen prosedürün belgelerinde yapılır. Yanıt üretimi isteğe bağlıdır; her atıf getirilen sayfalarla karşılaştırılır.')
        question = st.text_input('Sorunuz', key='flow_question', placeholder='What is the minimum annual turnover required?')
        with st.expander('Gelişmiş arama ayarları'):
            strategy = st.selectbox('Parça stratejisi', ['fixed','section'], format_func=lambda x:'Sabit' if x=='fixed' else 'Bölüm', key='flow_strategy')
            hybrid = st.checkbox('Hibrit arama', True, key='flow_hybrid')
            parent = st.checkbox('Üst sayfa bağlamı', True, key='flow_parent')
            focus = st.checkbox('Kriter ve sayfa odaklı arama', True, key='flow_focus', disabled=not parent)
            rerank = st.checkbox('Yeniden sıralama', False, key='flow_rerank')
        search_signature = json.dumps([procedure_id, question.strip(), strategy, hybrid, parent, rerank, focus], ensure_ascii=False)
        if st.session_state.get('flow_search_signature') != search_signature:
            for key in ('flow_hits', 'flow_hits_query', 'flow_scope_skipped', 'flow_answer', 'flow_search_signature'):
                st.session_state.pop(key, None)
        if st.button('Kaynakları ara', key='flow_search', type='primary'):
            if not procedure_id:
                st.error('Önce İlan adımında bir prosedür seçin.')
            elif not question.strip(): st.error('Bir soru yazın.')
            else:
                try:
                    from app.search_cache import get_search
                    with st.spinner('Kaynaklar aranıyor…'):
                        hits = get_search().search(question, strategy=strategy, hybrid=hybrid, parent=parent, rerank=rerank, focus=focus, procedure_ids=[procedure_id])
                    st.session_state['flow_hits'] = hits
                    st.session_state['flow_hits_query'] = question
                    st.session_state['flow_search_signature'] = search_signature
                    st.session_state['flow_scope_skipped'] = getattr(hits, 'scope_unknown_documents_skipped', 0)
                    st.session_state.pop('flow_answer', None)
                except (ImportError, OSError, RuntimeError) as exc: st.error(f'Arama kullanılamıyor: {exc}')
        hits = st.session_state.get('flow_hits', [])
        skipped = st.session_state.get('flow_scope_skipped', 0)
        if skipped: st.info(f'Kapsam metaverisi bilinmeyen {skipped} belge atlandı.')
        if hits:
            from core.generation.answer import document_names
            names = document_names()
            st.markdown(f'**{len(hits)} kaynak bulundu**')
            for i, hit in enumerate(hits):
                doc = hit.get('document_name') or names.get(hit['document_id'], hit['document_id'][:12])
                with st.expander(f"{i+1}. {doc} · sayfa {hit['page']}", expanded=(i == 0)):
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
                    combined = st.checkbox('Deneysel birleşik kaynak yanıtı (C+)', key='flow_combined')
                    prompt = ('advanced' if combined else st.radio('Prompt', ['advanced','advanced_v3','baseline'], format_func=lambda value: {'advanced':'Gelişmiş (atıf ve belirsizlik)', 'advanced_v3':'Koşul odaklı (deneysel)', 'baseline':'Temel'}[value], key='flow_prompt', horizontal=True))
                    if st.button('Yanıt üret', key='flow_generate'):
                        try:
                            with st.spinner('Model yükleniyor ve yanıt üretiliyor. İlk çalıştırmada CPU üzerinde 1–3 dakika sürebilir…'):
                                from app.live_scoped_qa import live_answer, display_result
                                scoped = live_answer(conn, st.session_state.get('flow_hits_query', question), hits)
                                if scoped is not None:
                                    result = display_result(scoped, hits)
                                elif combined:
                                    from app.grounded_qa import combined_base, generate_combined_answer
                                    model = get_model(combined_base(DEFAULT_BASE), None, 'cuda', True)
                                    result = generate_combined_answer(model, st.session_state.get('flow_hits_query', question), hits[:5])
                                else:
                                    model = get_model(DEFAULT_BASE, None)
                                    from core.generation.answer import generate_answer
                                    result = generate_answer(model, st.session_state.get('flow_hits_query', question), hits[:5], prompt)
                            if result.get('unsupported'):
                                st.warning('⛔ Kaynaklarda doğrulanamadı. Model çıktısı yanıt olarak gösterilmiyor. Kaynak sayfalarını inceleyin.')
                                for passage in result.get('candidate_passages', []):
                                    st.caption(f"İlgili kaynak adayı · {passage['document']} s.{passage['page']} · inceleme gerekli")
                                    st.text(passage['text'])
                            if result.get('insufficient'):
                                st.info('Yetersiz kanıt: getirilen sayfalar bu soruyu yanıtlamıyor.')
                            if not result.get('unsupported') and not result.get('insufficient'):
                                st.subheader('Yanıt')
                                if combined: st.caption('Deneysel C+ · ' + result.get('answer_mode', 'advanced'))
                                st.write(result['answer'] or '(boş)')
                                for excerpt in result.get('source_excerpts', []):
                                    st.caption(f"Kaynak bağlamı · {excerpt['document']} s.{excerpt['page']}")
                                    st.text(excerpt['text'])
                            if result['uncertainty']: st.caption('Belirsizlik: ' + result['uncertainty'])
                            if result['valid_citations']:
                                st.success('Kaynakla eşleşen atıflar: ' + ', '.join(f'{d} s.{p}' for d,p in result['valid_citations']))
                                if not result.get('unsupported'):
                                    for d, p in result['valid_citations']:
                                        match = next((h for h in hits[:5] if h.get('page') == p and (h.get('document_name') or names.get(h['document_id'], h['document_id'][:12])) == d), None)
                                        if match:
                                            with st.expander(f'Atıf yapılan sayfa: {d} s.{p}'):
                                                st.text(match.get('context') or match.get('text') or '')
                            if result['invalid_citations']: st.error('Getirilen kaynaklarla eşleşmeyen atıflar: ' + ', '.join(f'{d or "?"} s.{p}' for d,p in result['invalid_citations']))
                            st.caption('Model yanıtı otomatik doğrulanmış değildir; atıf yapılan sayfayı okuyun.')
                        except (ImportError, OSError, ValueError, RuntimeError) as exc: st.error(f'Yerel model yüklenemedi: {exc}')
        elif st.session_state.get('flow_hits_query'):
            st.info('Bu prosedür kapsamında kaynak bulunamadı.')
