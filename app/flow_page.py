"""Guided company-to-tender workflow for the Streamlit prototype."""
from app.presentation_mode import show_details
import json

from core.growth.compare import compare_growth
from core.decision_engine.validated import assess_requirement
from core.decision_engine.source_groups import group_source_rows
from database.requirement_reviews import apply_linked_reviews
from app.flow_ui import (CURRENCIES, describe_expression, fact_template, facts_from_form, form_defaults, preview_label,
                         reason_label, review_label, render_criteria, render_review_context, render_scenarios, status_label)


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
    return group_source_rows(apply_linked_reviews(conn, items))


def _notice_text(row):
    return row['label']


def _procedure_options(conn, query):
    from database.demo_notices import demo_notice_metadata
    metadata = demo_notice_metadata(conn)
    procedures = [dict(r) for r in conn.execute(
        """select p.id,p.title,p.country,
                  (select count(*) from documents d where d.procedure_id=p.id) document_count,
                  (select count(*) from (select distinct document_id,page,lot_id,original_text
                    from requirements r where r.procedure_id=p.id)) requirement_count
           from procedures p
           where exists(select 1 from documents d where d.procedure_id=p.id)
              or exists(select 1 from requirements r where r.procedure_id=p.id)
           order by p.id""").fetchall()]
    by_id = {p['id']: {**p, 'priority': True, 'demo_metadata': metadata.get(p['id'])}
             for p in procedures}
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
        title = ((option.get('demo_metadata') or {}).get('title') or option.get('title')
                 or (option.get('notice') or {}).get('notice_title') or 'Untitled')
        if option['priority']:
            documents = int(option['document_count'])
            criteria = int(option['requirement_count'])
            document_word = 'document' if documents == 1 else 'documents'
            criterion_word = 'criterion' if criteria == 1 else 'criteria'
            ref = title if title == option['id'] else f"{option['id']} · {title}"
            option['label'] = f"Notices with documents and criteria · {ref} · {documents} {document_word} · {criteria} {criterion_word}"
        elif option['notice']:
            n = option['notice']
            option['label'] = f"TED notice · {option['id']} · {title} · {n.get('published') or 'date unknown'} · {n.get('form_type') or 'type unknown'}"
        else:
            option['label'] = f"{option['id']} · {title}"
        searchable = [option['id'], title, option.get('country'),
                      (option.get('demo_metadata') or {}).get('official_reference'),
                      (option.get('demo_metadata') or {}).get('notice_number')]
        for n in ns:
            searchable.extend(n.get(k) for k in ('id','procedure_id','published','form_type','source_url','raw_json','notice_title'))
        option['_search'] = ' '.join(str(x or '') for x in searchable).lower()
    return [p for p in options if not query or query in p['_search']], len(notices)


def _fact_inputs(st, defaults, key, help_suffix='', fields=('turnover', 'capacity')):
    """Common company facts as form fields; returns the values (None = empty)."""
    values = {}
    if 'turnover' in fields:
        c1, c2, c3 = st.columns([2, 2, 1])
        values['turnover_average'] = c1.number_input('Average annual turnover (last 2 years)', min_value=0.0, step=10000.0, format='%.0f',
                                                     value=defaults.get('turnover_average'), key=f'{key}_tavg', help='Leave blank to treat as Unknown.' + help_suffix)
        values['turnover_latest_year'] = c2.number_input('Latest-year turnover', min_value=0.0, step=10000.0, format='%.0f',
                                                         value=defaults.get('turnover_latest_year'), key=f'{key}_tlast', help='Leave blank to treat as Unknown.' + help_suffix)
        currency = defaults.get('currency') or 'EUR'
        options = list(CURRENCIES) + ([currency] if currency not in CURRENCIES else [])
        values['currency'] = c3.selectbox('Currency', options, index=options.index(currency), key=f'{key}_cur')
    if 'capacity' in fields:
        c4, c5, c6 = st.columns([2, 1, 1])
        values['certifications'] = c4.text_input('Certifications (comma-separated)', value=defaults.get('certifications') or '', key=f'{key}_certs', placeholder='ISO 27001, ISO 9001')
        values['similar_projects'] = c5.number_input('Number of similar projects', min_value=0, step=1, value=defaults.get('similar_projects'), key=f'{key}_proj')
        values['staff_count'] = c6.number_input('Staff count', min_value=0, step=1, value=defaults.get('staff_count'), key=f'{key}_staff')
    return values


def _parse_json_object(text, what):
    value = json.loads(text or '{}')
    if not isinstance(value, dict):
        raise ValueError(f'{what} JSON must be an object')
    return value


def render(st, conn):
    from app.theme import page_header
    page_header(st, 'Live demo', 'Examined criteria only; this does not establish eligibility or predict winning.')
    company_tab, notice_tab, requirements_tab, scenario_tab, question_tab = st.tabs(
        ['1. Company', '2. Notice', '3. Requirements', '4. Scenario', '5. Question']
    )

    with company_tab:
      st.caption('Create a company profile with its financial and technical capabilities.')
      with st.container(width=1080, gap='small'):
        companies = [dict(r) for r in conn.execute('select * from companies order by name,id')]
        options = [{'id': '__new__', 'name': 'New company', 'profile_json': '{}', 'synthetic': 1}, *companies]
        first, second = st.columns([1, 1])
        selected = first.selectbox('Select or create a profile', options,
                                format_func=lambda x: x['name'] if x['id'] == '__new__' else x['name'] + (' (synthetic)' if x['synthetic'] else ''),
                                key='flow_company')
        default_name = '' if selected['id'] == '__new__' else selected['name']
        default_facts = selected['profile_json'] if selected['id'] != '__new__' else '{}'
        try: saved_facts = json.loads(default_facts)
        except (ValueError, TypeError): saved_facts = {}
        name = second.text_input('Company name', value=default_name, key=f"flow_name_{selected['id']}")
        synthetic = st.checkbox('Synthetic company (not real company data)', value=bool(selected['synthetic']), key=f"flow_synthetic_{selected['id']}")
        defaults = form_defaults(saved_facts if isinstance(saved_facts, dict) else {})
        form_values = _fact_inputs(st, defaults, f"flow_form_{selected['id']}", fields=('turnover',))
        form_values.update(_fact_inputs(st, defaults, f"flow_form_{selected['id']}", fields=('capacity',)))
        st.caption('A blank fact leaves a criterion Unknown and is never counted as satisfied.')
        save_action, advanced = st.columns([1, 3])
        facts = default_facts
        if show_details():
            with advanced.expander('Details · edit all facts as JSON', expanded=False):
                facts = st.text_area('Company facts JSON', value=default_facts, key=f"flow_facts_{selected['id']}")
                st.caption('Enter facts not covered by the form here, such as language level or GDPR compliance. Values changed in the form override the JSON values.')
        if save_action.button('Save profile', key='flow_save_company', type='primary'):
            try:
                profile = facts_from_form(_parse_json_object(facts, 'Company facts'), form_values, defaults)
                if not name.strip():
                    raise ValueError('Company name is required')
                ident = selected['id'] if selected['id'] != '__new__' else name.strip()
                conn.execute('insert into companies(id,name,profile_json,synthetic) values(?,?,?,?) on conflict(id) do update set name=excluded.name,profile_json=excluded.profile_json,synthetic=excluded.synthetic',
                             (ident, name.strip(), json.dumps(profile, ensure_ascii=False), int(synthetic)))
                conn.commit()
                st.session_state['flow_company_id'] = ident
                st.success('Profile saved.')
                st.rerun()
            except (ValueError, TypeError) as exc:
                st.error(str(exc))
        if selected['id'] != '__new__':
            st.session_state['flow_company_id'] = selected['id']

    with notice_tab:
        st.caption('Select a public tender and inspect its associated documents.')
        search_col, page_col = st.columns([4, 1])

        query = search_col.text_input('Search notices', key='flow_notice_filter', help='Notices with documents and criteria appear first. Search by TED notice number, procedure ID, or title.').strip().lower()
        filtered, notice_total = _procedure_options(conn, query)
        st.caption(f'{notice_total} TED notices · {len(filtered)} / {len(_procedure_options(conn, "")[0])} procedures shown.')
        page_size = 25
        pages = max(1, (len(filtered) + page_size - 1) // page_size)
        if int(st.session_state.get('flow_notice_page', 1)) > pages:
            st.session_state['flow_notice_page'] = 1
        page_num = page_col.number_input('Page', 1, pages, 1, key='flow_notice_page')
        shown = filtered[(int(page_num)-1)*page_size:int(page_num)*page_size]
        if not shown:
            st.info('No procedures match this filter.')
            st.session_state.pop('flow_procedure_id', None)
        else:
            prior = st.session_state.get('flow_procedure_id')
            default_index = next((i for i, row in enumerate(shown) if row['id'] == prior), 0)
            procedure = st.selectbox('Select a procedure', shown, index=default_index, format_func=_notice_text, key='flow_notice_choice')
            previous_procedure = st.session_state.get('flow_procedure_id')
            if previous_procedure != procedure['id']:
                st.session_state.pop('flow_hits', None)
                st.session_state.pop('flow_hits_query', None)
                st.session_state.pop('flow_pre_rerank', None)
                st.session_state.pop('flow_scope_skipped', None)
            st.session_state['flow_procedure_id'] = procedure['id']
            notice = procedure.get('notice')
            raw = {}
            if notice:
                try: raw = json.loads(notice.get('raw_json') or '{}')
                except (ValueError, TypeError): raw = {}
            from app.notice_details import render_notice
            documents = [dict(r) for r in conn.execute('select id,source_url,pages,version,verification_status,lot_id from documents where procedure_id=? order by id', (procedure['id'],)).fetchall()]
            render_notice(st, procedure, raw, notice, documents, len(_requirements(conn, procedure['id'])))

    procedure_id = st.session_state.get('flow_procedure_id')
    company_id = st.session_state.get('flow_company_id')
    profile = {}
    company = conn.execute('select * from companies where id=?', (company_id,)).fetchone() if company_id else None
    if company:
        try: profile = json.loads(company['profile_json'])
        except (ValueError, TypeError): profile = {}

    review_revision = conn.execute('select coalesce(max(event_id), 0) from requirement_review_links').fetchone()[0]
    context_signature = json.dumps([company_id, procedure_id, profile, review_revision],
                                   sort_keys=True, ensure_ascii=False)
    if st.session_state.get('flow_growth_context') != context_signature:
        st.session_state.pop('flow_growth_outputs', None)
        st.session_state['flow_growth_context'] = context_signature

    with requirements_tab:
        st.caption('Compare extracted tender requirements with company facts. Drafts require human review.')
        st.subheader('Examined requirements')
        st.caption('Fixed rules compare each criterion with company facts. The language model does not make the decision.')
        if not procedure_id:
                st.info('Select a procedure in step 2, Notice.')
        else:
            if company:
                st.caption(f"Company: {company['name']}" + (' (synthetic)' if company['synthetic'] else ''))
            else:
                st.warning('No company profile is selected; all criteria appear as "Unknown."')
            reqs = _requirements(conn, procedure_id)
            if not reqs:
                st.info("No structured criteria are available for this procedure. Go to the 'Review' page for human review of candidate criteria.")
            else:
                evaluated = []
                for req in reqs:
                    result = assess_requirement(req, profile)
                    evaluated.append((req, result))
                render_criteria(st, evaluated)
                if show_details():
                    with st.expander('Details for each criterion', expanded=False):
                        for req, result in evaluated:
                            text = req['original_text'] or ''
                            short = text if len(text) <= 90 else text[:87] + '…'
                            with st.expander(f"{status_label(result['status'])} · {short}"):
                                st.text(text)
                                doc = req.get('source_url') or req.get('document_id') or 'Unknown'
                                st.caption(f"Source: {doc} · p.{req.get('page') or 'Unknown'} · {review_label(req.get('verification_status'))}")
                                if req.get('source_row_ids'):
                                    st.caption('Records linked to the same source: ' + ', '.join(req['source_row_ids']))
                                if req.get('source_variants'):
                                    for variant in req['source_variants']:
                                        st.caption(str(variant.get('id')) + ' · ' + review_label(variant.get('verification_status')))
                                        st.write(describe_expression(variant.get('expression')))
                                render_review_context(st, req)
                                if req.get('source_proposal') and not req.get('human_review'):
                                    proposal = req['source_proposal']
                                    st.markdown('**Technical correction proposal · awaiting human review**')
                                    st.write(proposal['note'])
                                    st.json(proposal['expression'])
                                if result.get('preview_status'):
                                    label = 'Technical proposal preview: ' if req.get('source_proposal') else 'Draft expression preview: '
                                    st.caption(label + preview_label(result['preview_status']) +
                                               ' · Not all source conditions have been verified.')
                                label = ('Unreviewed structured expression: ' if req.get('summary_review')
                                         else 'Criterion: ')
                                st.write(label + describe_expression(req.get('expression')))
                                if req.get('verification_status') == 'human_verified':
                                    template = fact_template(req.get('expression'))
                                    if template:
                                        st.caption('Company facts input shape. Enter facts in the profile JSON. '
                                                   'Set evidence_reviewed only after separately reviewing the evidence.')
                                        st.code(json.dumps(template, indent=2, ensure_ascii=False), language='json')
                                st.write(reason_label(result, req, profile))
                st.caption('Missing sources, expressions, or company facts leave the result Unknown; an unknown criterion is never shown as satisfied.')

    with scenario_tab:
        st.caption('Explore how a hypothetical investment affects examined requirements, such as turnover or certification.')
        if not company:
            st.info('Save a profile in step 1, Company, first.')
        else:
            if st.session_state.get('flow_scenario_company') != company['id']:
                st.session_state['flow_selected_scenarios'] = []
                st.session_state['flow_scenario_company'] = company['id']
            saved = {r['id']: dict(r) for r in conn.execute('select * from scenarios where company_id=? order by name,id', (company['id'],))}
            choices, action = st.columns([3, 1], vertical_alignment='bottom')
            selected_ids = choices.multiselect('Scenarios to compare', list(saved), format_func=lambda ident: saved[ident]['name'], key='flow_selected_scenarios')
            selected_scenarios = [saved[ident] for ident in selected_ids]
            loaded = selected_scenarios[-1] if selected_scenarios else None
            loaded_signature = json.dumps([company['id'], loaded], sort_keys=True, ensure_ascii=False)
            base_changes = _parse_json_object(loaded['changes_json'], 'Changes') if loaded else {}
            defaults = form_defaults(base_changes)
            if not any(field in base_changes for field in ('turnover_average', 'turnover_latest_year')):
                defaults['currency'] = form_defaults(profile).get('currency', 'EUR')
            default_name = loaded['name'] if loaded else 'Scenario 1'
            default_cost = float(loaded['cost_amount'] or 0) if loaded else 0.0
            default_currency = (loaded['cost_currency'] or 'EUR') if loaded else 'EUR'
            default_changes = json.dumps(base_changes, ensure_ascii=False)
            if st.session_state.get('flow_loaded_scenario') != loaded_signature:
                st.session_state.update({
                    'flow_scenario_name': default_name, 'flow_scenario_cost': default_cost,
                    'flow_scenario_currency': default_currency, 'flow_scenario_changes': default_changes,
                    'flow_scenario_form_tavg': defaults['turnover_average'],
                    'flow_scenario_form_tlast': defaults['turnover_latest_year'],
                    'flow_scenario_form_cur': defaults['currency'],
                    'flow_scenario_form_certs': defaults['certifications'],
                    'flow_scenario_form_proj': defaults['similar_projects'],
                    'flow_scenario_form_staff': defaults['staff_count'],
                })
                st.session_state['flow_loaded_scenario'] = loaded_signature
            if loaded:
                st.caption(f"Editing scenario: {loaded['name']}. Compare uses saved values.")
            name_col, cost_col, currency_col = st.columns([2, 2, 1])
            scenario_name = name_col.text_input('Scenario name', default_name, key='flow_scenario_name')
            st.caption('Only populated fields will change.')
            scenario_values = _fact_inputs(st, defaults, 'flow_scenario_form')
            cost = cost_col.number_input('Hypothetical investment cost', min_value=0.0, value=default_cost, key='flow_scenario_cost')
            currency = currency_col.text_input('Cost currency', default_currency, key='flow_scenario_currency')
            save, advanced = st.columns([1, 3])
            changes_text = default_changes
            if show_details():
                with advanced.expander('Details · enter changes as JSON'):
                    changes_text = st.text_area('Hypothetical changes JSON', changes_text, key='flow_scenario_changes')
            if save.button('Save scenario', key='flow_save_scenario'):
                try:
                    changes = facts_from_form(_parse_json_object(changes_text, 'Changes'), scenario_values, defaults)
                    if not scenario_name.strip(): raise ValueError('Scenario name is required')
                    if not changes: raise ValueError('Enter at least one change')
                    ident = company['id'] + ':' + scenario_name.strip()
                    conn.execute('insert into scenarios(id,company_id,name,changes_json,cost_amount,cost_currency) values(?,?,?,?,?,?) on conflict(id) do update set changes_json=excluded.changes_json,cost_amount=excluded.cost_amount,cost_currency=excluded.cost_currency', (ident, company['id'], scenario_name.strip(), json.dumps(changes, ensure_ascii=False), cost, currency))
                    conn.commit(); st.success('Scenario saved.'); st.rerun()
                except (ValueError, TypeError) as exc: st.error(str(exc))
            selection_signature = json.dumps([(x['id'], x['changes_json']) for x in selected_scenarios], ensure_ascii=False)
            if st.session_state.get('flow_growth_selection') != selection_signature:
                st.session_state.pop('flow_growth_outputs', None)
                st.session_state['flow_growth_selection'] = selection_signature
            if action.button('Compare scenarios', key='flow_compare', type='primary'):
                try:
                    rows = conn.execute('select r.*,d.source_url,d.version,d.procedure_id as document_procedure_id,d.lot_id as document_lot_id from requirements r left join documents d on d.id=r.document_id').fetchall()
                    requirements = []
                    for row in rows:
                        item = dict(row)
                        try: item['expression'] = json.loads(item.get('expression_json') or '')
                        except (ValueError, TypeError): item['expression'] = None
                        item['document_name'] = item.get('source_url') or item.get('document_id')
                        requirements.append(item)
                    requirements = apply_linked_reviews(conn, requirements)
                    scenarios = [{'id': item['id'], 'name': item['name'], 'changes': json.loads(item['changes_json'])} for item in selected_scenarios]
                    output = compare_growth(requirements, profile, scenarios)
                    selected_requirements = [item for item in requirements if item.get('procedure_id') == procedure_id]
                    st.session_state['flow_growth_outputs'] = {
                        'Selected procedure': compare_growth(selected_requirements, profile, scenarios),
                        'All examined procedures': output,
                    }
                    st.session_state['flow_growth_scenario_names'] = [x['name'] for x in selected_scenarios]
                except (ValueError, TypeError) as exc: st.error(str(exc))
            outputs = st.session_state.get('flow_growth_outputs')
            if outputs:
                st.caption('Scenario values are hypothetical; results are based only on examined criteria.')
                st.markdown('### Selected procedure')
                render_scenarios(st, outputs['Selected procedure'])
                with st.expander('All examined procedures'):
                    render_scenarios(st, outputs['All examined procedures'])

    with question_tab:
        entry, action = st.columns([4, 1], vertical_alignment='bottom')
        st.caption('Ask a question and inspect the evidence behind the answer.')
        st.caption('Search covers the selected procedure only. Answers are optional. Citations are checked against retrieved pages.')
        question = entry.text_input('Your question', key='flow_question')
        with st.expander('Advanced search settings'):
            strategy = st.selectbox('Chunking strategy', ['fixed','section'], format_func=lambda x:'Fixed' if x=='fixed' else 'Section', key='flow_strategy')
            hybrid = st.checkbox('Hybrid search', True, key='flow_hybrid')
            parent = st.checkbox('Parent page context', True, key='flow_parent')
            focus = st.checkbox('Criterion and page focus', True, key='flow_focus', disabled=not parent)
            rerank = st.checkbox('Reranking', True, key='flow_rerank',
                                 help='A cross-encoder re-scores the candidates; its rank is fused with the search rank.')
        search_signature = json.dumps([procedure_id, question.strip(), strategy, hybrid, parent, rerank, focus], ensure_ascii=False)
        if st.session_state.get('flow_search_signature') != search_signature:
            for key in ('flow_hits', 'flow_hits_query', 'flow_pre_rerank', 'flow_scope_skipped', 'flow_answer', 'flow_search_signature'):
                st.session_state.pop(key, None)
        if action.button('Search sources', key='flow_search', type='primary'):
            if not procedure_id:
                st.error('Select a procedure in step 2, Notice, first.')
            elif not question.strip(): st.error('Enter a question.')
            else:
                try:
                    from app.search_cache import get_search
                    with st.spinner('Searching sources…'):
                        hits = get_search().search(question, strategy=strategy, hybrid=hybrid, parent=parent, rerank=rerank, rerank_mode='fuse', focus=focus, procedure_ids=[procedure_id])
                    st.session_state['flow_hits'] = hits
                    st.session_state['flow_pre_rerank'] = getattr(hits, 'pre_rerank', None)
                    st.session_state['flow_hits_query'] = question
                    st.session_state['flow_search_signature'] = search_signature
                    st.session_state['flow_scope_skipped'] = getattr(hits, 'scope_unknown_documents_skipped', 0)
                    st.session_state.pop('flow_answer', None)
                except (ImportError, OSError, RuntimeError) as exc: st.error(f'Search is unavailable: {exc}')
        hits = st.session_state.get('flow_hits', [])
        skipped = st.session_state.get('flow_scope_skipped', 0)
        if skipped:
            unit = 'document' if skipped == 1 else 'documents'
            st.caption(f'Skipped {skipped} {unit} with unknown scope metadata.')
        if hits:
            from core.generation.answer import document_names
            names = document_names()
            from app.flow_ui import render_rerank_comparison
            answered = False
            try:
                from core.models.local_model import DEFAULT_BASE
                from app.model_cache import demo_nf4, get_answer_model, get_model
                available = True
            except ImportError:
                available = False
            if not available:
                st.info('Local model dependencies are unavailable; showing sources only.')
            else:
                toggle, generate_action = st.columns([3, 1], vertical_alignment='center')
                generate = toggle.checkbox('Generate an answer from these sources', key='flow_generate_answer')
                if not generate:
                    st.caption('Answer generation is optional; the model loads only when you click Generate answer.')
                else:
                    import os
                    scoped_only = os.environ.get('TENDERAI_SCOPED_ONLY') == '1'
                    with st.expander('Answer settings'):
                        direct = not scoped_only and (st.checkbox('Use the generative model directly', value=demo_nf4(), key='flow_direct_generator') if show_details() else demo_nf4())
                        short = not scoped_only and (st.checkbox('Generate short answer', value=demo_nf4(), key='flow_short_answer') if show_details() else demo_nf4())
                        combined = show_details() and st.checkbox('Experimental combined source answer (C+)', key='flow_combined')
                        prompt = ('advanced' if combined else st.radio('Prompt', ['advanced','advanced_v3','baseline'] if show_details() else ['advanced','baseline'], format_func=lambda value: {'advanced':'Advanced (citations and uncertainty)', 'advanced_v3':'Condition-focused (experimental)', 'baseline':'Baseline'}[value], key='flow_prompt', horizontal=True))
                    if generate_action.button('Generate answer', key='flow_generate', type='primary'):
                        try:
                            with st.spinner('Checking the retrieved sources…'):
                                from app.live_scoped_qa import live_answer, display_result
                                scoped = None if direct else live_answer(conn, st.session_state.get('flow_hits_query', question), hits)
                                named_hits = [dict(h, document_name=h.get('document_name') or names.get(h['document_id'])) for h in hits]
                                result = display_result(scoped, named_hits) if scoped is not None else None
                                generator_used = result is None
                                if result is None and combined:
                                    from app.grounded_qa import combined_base, generate_combined_answer
                                    model = get_model(combined_base(DEFAULT_BASE), None, 'cuda', True)
                                    result = generate_combined_answer(model, st.session_state.get('flow_hits_query', question), hits[:5])
                                elif result is None:
                                    generator_used = True
                                    model = get_answer_model()
                                    from core.generation.answer import generate_answer
                                    result = generate_answer(model, st.session_state.get('flow_hits_query', question), hits[:5], prompt)
                                if short and generator_used:
                                    from core.generation.short_answer import generate_short_answer
                                    result = dict(result, short_answer=generate_short_answer(
                                        model, st.session_state.get('flow_hits_query', question), result))
                            answered = True
                            if result.get('unsupported') or result.get('insufficient'):
                                st.subheader('Answer')
                            if result.get('unsupported'):
                                st.warning('Could not verify this in the sources. The model output is not shown as an answer. Review the source pages.')
                                for passage in result.get('candidate_passages', []):
                                    st.caption(f"Relevant source candidate · {passage['document']} p.{passage['page']} · review required")
                                    st.text(passage['text'])
                            if result.get('insufficient'):
                                from app.answer_panel import INSUFFICIENT_EVIDENCE
                                st.write(INSUFFICIENT_EVIDENCE)
                                if not generator_used:
                                    from app.answer_panel import review_passage, render_excerpt
                                    passage = review_passage(question, hits, names)
                                    if passage:
                                        st.caption('Retrieved passage for review only. No answer was verified.')
                                        render_excerpt(st, passage)
                            if not result.get('unsupported') and not result.get('insufficient'):
                                from app.answer_panel import render_supported_answer
                                render_supported_answer(st, result, combined)
                            if not combined:
                                from app.answer_panel import _answer_source_label
                                st.caption(_answer_source_label(generator_used))
                            if result['uncertainty']: st.caption('Uncertainty: ' + result['uncertainty'])
                            if result['valid_citations']:
                                st.caption('Citations matching sources: ' + ', '.join(f'{d} p.{p}' for d,p in result['valid_citations']))
                                if not result.get('unsupported'):
                                    for d, p in result['valid_citations']:
                                        match = next((h for h in hits[:5] if h.get('page') == p and (h.get('document_name') or names.get(h['document_id'], h['document_id'][:12])) == d), None)
                                        if match:
                                            with st.expander(f'Cited page: {d}, p. {p}'):
                                                st.text(match.get('context') or match.get('text') or '')
                            if result['invalid_citations']: st.error('Citations not matching retrieved sources: ' + ', '.join(f'{d or "?"} p.{p}' for d,p in result['invalid_citations']))
                            st.caption('The model answer is not automatically verified; read the cited page.')
                        except (ImportError, OSError, ValueError, RuntimeError) as exc: st.error(f'Local model loading failed: {exc}')
            st.markdown(f'**{len(hits)} sources found**')
            for i, hit in enumerate(hits):
                doc = hit.get('document_name') or names.get(hit['document_id'], 'Document')
                with st.expander(f"{i+1}. {doc}, p. {hit['page']}", expanded=(not answered and i == 0)):
                    st.text(hit.get('context') or hit.get('text') or '')
            st.caption('Sources are search results within the selected procedure scope; they are not criterion decisions.')
            render_rerank_comparison(st, st.session_state.get('flow_pre_rerank'), hits, names)
        elif st.session_state.get('flow_hits_query'):
            st.info('No sources found within this procedure.')
