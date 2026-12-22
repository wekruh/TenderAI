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
        title = option.get('title') or (option.get('notice') or {}).get('notice_title') or 'Untitled'
        if option['priority']:
            documents = int(option['document_count'])
            criteria = int(option['requirement_count'])
            document_word = 'document' if documents == 1 else 'documents'
            criterion_word = 'criterion' if criteria == 1 else 'criteria'
            option['label'] = f"Notices with documents and criteria · {option['id']} · {title} · {documents} {document_word} · {criteria} {criterion_word}"
        elif option['notice']:
            n = option['notice']
            option['label'] = f"TED notice · {option['id']} · {title} · {n.get('published') or 'date unknown'} · {n.get('form_type') or 'type unknown'}"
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
    values['turnover_average'] = c1.number_input('Average annual turnover (last 2 years)', min_value=0.0, step=10000.0, format='%.0f',
                                                 value=defaults.get('turnover_average'), key=f'{key}_tavg', help='Leave blank to treat as Unknown.' + help_suffix)
    values['turnover_latest_year'] = c2.number_input('Latest-year turnover', min_value=0.0, step=10000.0, format='%.0f',
                                                     value=defaults.get('turnover_latest_year'), key=f'{key}_tlast', help='Leave blank to treat as Unknown.' + help_suffix)
    currency = defaults.get('currency') or 'EUR'
    options = list(CURRENCIES) + ([currency] if currency not in CURRENCIES else [])
    values['currency'] = c3.selectbox('Currency', options, index=options.index(currency), key=f'{key}_cur')
    c4, c5, c6 = st.columns([2, 1, 1])
    values['certifications'] = c4.text_input('Certifications (comma-separated)', value=defaults.get('certifications') or '', key=f'{key}_certs',
                                             placeholder='ISO 27001, ISO 9001')
    values['similar_projects'] = c5.number_input('Number of similar projects', min_value=0, step=1, value=defaults.get('similar_projects'), key=f'{key}_proj')
    values['staff_count'] = c6.number_input('Staff count', min_value=0, step=1, value=defaults.get('staff_count'), key=f'{key}_staff')
    return values


def _parse_json_object(text, what):
    value = json.loads(text or '{}')
    if not isinstance(value, dict):
        raise ValueError(f'{what} JSON must be an object')
    return value


def render(st, conn):
    st.header('Flow')
    st.caption('Move from a company profile to examined criteria, scenarios, and source-backed questions in one flow. '
               'Results describe examined criteria only; they do not determine eligibility or the probability of winning.')
    company_tab, notice_tab, requirements_tab, scenario_tab, question_tab = st.tabs(
        ['1. Company', '2. Notice', '3. Requirements', '4. Scenario', '5. Question']
    )

    with company_tab:
        st.subheader('Company profile')
        st.caption('Enter the company facts you know. A blank fact makes the relevant criterion "Unknown"; it is never counted as satisfied.')
        companies = [dict(r) for r in conn.execute('select * from companies order by name,id')]
        options = [{'id': '__new__', 'name': 'New company', 'profile_json': '{}', 'synthetic': 1}, *companies]
        selected = st.selectbox('Select or create a profile', options,
                                format_func=lambda x: x['name'] if x['id'] == '__new__' else x['name'] + (' (synthetic)' if x['synthetic'] else ''),
                                key='flow_company')
        default_name = '' if selected['id'] == '__new__' else selected['name']
        default_facts = selected['profile_json'] if selected['id'] != '__new__' else '{}'
        try: saved_facts = json.loads(default_facts)
        except (ValueError, TypeError): saved_facts = {}
        name = st.text_input('Company name', value=default_name, key=f"flow_name_{selected['id']}")
        synthetic = st.checkbox('Synthetic company (not real company data)', value=bool(selected['synthetic']), key=f"flow_synthetic_{selected['id']}")
        defaults = form_defaults(saved_facts if isinstance(saved_facts, dict) else {})
        form_values = _fact_inputs(st, defaults, f"flow_form_{selected['id']}")
        with st.expander('Advanced: edit all facts as JSON'):
            facts = st.text_area('Company facts JSON', value=default_facts, key=f"flow_facts_{selected['id']}")
            st.caption('Enter facts not covered by the form here (for example, language level or GDPR compliance). Example: '
                       '{"gdpr_compliance": {"value": true}, "turnover_average": {"value": 700000, "currency": "EUR"}}. '
                       'Values changed in the form override the JSON values.')
        if st.button('Save profile', key='flow_save_company', type='primary'):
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
        st.subheader('Select a procedure')
        st.caption('Notices with documents and criteria appear first. Search by TED notice number, procedure ID, or title.')
        query = st.text_input('Search notices', key='flow_notice_filter').strip().lower()
        filtered, notice_total = _procedure_options(conn, query)
        st.caption(f'{notice_total} TED notices · {len(filtered)} / {len(_procedure_options(conn, "")[0])} procedures shown.')
        page_size = 25
        pages = max(1, (len(filtered) + page_size - 1) // page_size)
        if int(st.session_state.get('flow_notice_page', 1)) > pages:
            st.session_state['flow_notice_page'] = 1
        page_num = st.number_input('Page', 1, pages, 1, key='flow_notice_page')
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
            with st.container(border=True):
                title = procedure.get('title') or raw.get('title') or 'Untitled'
                st.markdown(f"**{title}**")
                st.caption(f"Procedure: {procedure['id'] if not str(procedure['id']).startswith('__notice__') else 'Unknown'}")
                m1, m2, m3 = st.columns(3)
                m1.metric('Documents', procedure.get('document_count') or 0)
                m2.metric('Structured criteria', procedure.get('requirement_count') or 0)
                m3.metric('Country', procedure.get('country') or raw.get('buyer-country') or '—')
                details = {'TED notice': raw.get('publication-number') or (notice or {}).get('id'),
                           'Publication date': raw.get('publication-date') or (notice or {}).get('published'),
                           'Notice type': raw.get('form-type') or (notice or {}).get('form_type'),
                           'Buyer': raw.get('buyer-name'), 'Deadline': raw.get('deadline-date'),
                           'Estimated value': ' '.join(str(x) for x in (raw.get('estimated-value') or raw.get('tender-value'), raw.get('currency')) if x)}
                lines = [f'{k}: {v}' for k, v in details.items() if v]
                if lines:
                    st.caption(' · '.join(lines))
            documents = [dict(r) for r in conn.execute('select id,source_url,pages,version,verification_status,lot_id from documents where procedure_id=? order by id', (procedure['id'],)).fetchall()]
            if documents:
                dash = lambda v: '—' if v in (None, '') else v
                st.dataframe([{'Source URL': d['source_url'], 'Page count': dash(d['pages']), 'Version': dash(d['version']), 'Status': review_label(d['verification_status']), 'Lot': dash(d['lot_id']), 'Document': d['id']} for d in documents],
                             width='stretch', hide_index=True)
            else:
                st.info('No documents or criteria are linked to this procedure.')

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
        st.subheader('Examined requirements')
        st.caption('Each criterion is evaluated by the deterministic decision engine against the selected company facts. The language model does not make the decision.')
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
                counts = {s: sum(1 for _, r in evaluated if r['status'] == s) for s in ('satisfied', 'not_satisfied', 'unknown')}
                c1, c2, c3 = st.columns(3)
                c1.metric(status_label('satisfied'), counts['satisfied'])
                c2.metric(status_label('not_satisfied'), counts['not_satisfied'])
                c3.metric(status_label('unknown'), counts['unknown'])
                drafts = sum(1 for req, _ in evaluated if is_draft(req.get('verification_status')))
                if drafts:
                    st.warning(f'{drafts} / {len(evaluated)} criteria are Draft (not human reviewed). Results for these criteria are provisional.')
                st.dataframe([{'Criterion': req['original_text'], 'Status': status_label(r['status']), 'Page': req.get('page') or 'Unknown',
                               'Review status': review_label(req.get('verification_status'))} for req, r in evaluated],
                             width='stretch', hide_index=True,
                              column_config={'Criterion': st.column_config.TextColumn('Criterion', width='large')})
                st.markdown('**Details**')
                for req, result in evaluated:
                    text = req['original_text'] or ''
                    short = text if len(text) <= 90 else text[:87] + '…'
                    with st.expander(f"{status_label(result['status'])} · {short}"):
                        st.markdown(f"> {text}")
                        doc = req.get('source_url') or req.get('document_id') or 'Unknown'
                        st.caption(f"Source: {doc} · p.{req.get('page') or 'Unknown'} · {review_label(req.get('verification_status'))}")
                        if req.get('source_row_ids'):
                            st.caption('Records linked to the same source: ' + ', '.join(req['source_row_ids']))
                        if req.get('source_variants'):
                            for variant in req['source_variants']:
                                st.caption(str(variant.get('id')) + ' · ' + review_label(variant.get('verification_status')))
                                st.write(describe_expression(variant.get('expression')))
                        if req.get('source_proposal'):
                            proposal = req['source_proposal']
                            st.markdown('**Technical correction proposal · awaiting human review**')
                            st.write(proposal['note'])
                            st.json(proposal['expression'])
                        if result.get('preview_status'):
                            label = 'Technical proposal preview: ' if req.get('source_proposal') else 'Draft expression preview: '
                            st.caption(label + preview_label(result['preview_status']) +
                                       ' · Not all source conditions have been verified.')
                        st.write('Criterion: ' + describe_expression(req.get('expression')))
                        st.write(reason_label(result, req, profile))
                st.caption('Missing sources, expressions, or company facts leave the result Unknown; an unknown criterion is never shown as satisfied.')

    with scenario_tab:
        st.subheader('Investment scenario')
        st.caption('See which examined criteria change status after a hypothetical change, such as increased turnover or a new certification.')
        if not company:
            st.info('Save a profile in step 1, Company, first.')
        else:
            scenario_name = st.text_input('Scenario name', 'Scenario 1', key='flow_scenario_name')
            st.markdown('Facts to change (only populated fields will change):')
            empty = {'currency': form_defaults(profile).get('currency', 'EUR')}
            scenario_values = _fact_inputs(st, empty, 'flow_scenario_form')
            with st.expander('Advanced: enter changes as JSON'):
                changes_text = st.text_area('Hypothetical changes JSON', '{}', key='flow_scenario_changes')
            c1, c2 = st.columns([2, 1])
            cost = c1.number_input('Hypothetical investment cost', min_value=0.0, key='flow_scenario_cost')
            currency = c2.text_input('Cost currency', 'EUR', key='flow_scenario_currency')
            if st.button('Save scenario', key='flow_save_scenario'):
                try:
                    changes = facts_from_form(_parse_json_object(changes_text, 'Changes'), scenario_values, empty)
                    if not scenario_name.strip(): raise ValueError('Scenario name is required')
                    if not changes: raise ValueError('Enter at least one change')
                    ident = company['id'] + ':' + scenario_name.strip()
                    conn.execute('insert into scenarios(id,company_id,name,changes_json,cost_amount,cost_currency) values(?,?,?,?,?,?) on conflict(id) do update set changes_json=excluded.changes_json,cost_amount=excluded.cost_amount,cost_currency=excluded.cost_currency', (ident, company['id'], scenario_name.strip(), json.dumps(changes, ensure_ascii=False), cost, currency))
                    conn.commit(); st.success('Scenario saved.'); st.rerun()
                except (ValueError, TypeError) as exc: st.error(str(exc))
            saved = [dict(r) for r in conn.execute('select * from scenarios where company_id=? order by name,id', (company['id'],))]
            selected_scenarios = st.multiselect('Scenarios to compare', saved, format_func=lambda x:x['name'], key='flow_selected_scenarios')
            selection_signature = json.dumps([(x['id'], x['changes_json']) for x in selected_scenarios], ensure_ascii=False)
            if st.session_state.get('flow_growth_selection') != selection_signature:
                st.session_state.pop('flow_growth_outputs', None)
                st.session_state['flow_growth_selection'] = selection_signature
            if st.button('Compare scenarios', key='flow_compare', type='primary'):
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
                        'Selected procedure': compare_growth(selected_requirements, profile, scenarios),
                        'All examined procedures': output,
                    }
                    st.session_state['flow_growth_scenario_names'] = [x['name'] for x in selected_scenarios]
                except (ValueError, TypeError) as exc: st.error(str(exc))
            outputs = st.session_state.get('flow_growth_outputs')
            if outputs:
                st.warning('Scenario values are hypothetical; results are based only on examined criteria.')
                for scope_label, output in outputs.items():
                    container = st.container() if scope_label == 'Selected procedure' else st.expander(scope_label + ' (details)')
                    with container:
                        st.markdown('### ' + scope_label)
                        rows = scenario_rows(output)
                        if rows:
                            st.dataframe(rows, width='stretch', hide_index=True,
                                         column_config={'Criterion': st.column_config.TextColumn('Criterion', width='large')})
                        single = len(output['results']) <= 3  # Baseline + one scenario + its identical combination
                        for label, result in output['results'].items():
                            if single and label == 'Combined scenario':
                                continue
                            title = {'Baseline': 'Current status (Baseline)', 'Combined scenario': 'Combined scenario'}.get(label, label)
                            counts = {}
                            for op in result['opportunities']:
                                for state, n in op['counts'].items(): counts[state] = counts.get(state, 0) + n
                            line = ' · '.join(f"{status_label(s)}: {counts.get(s, 0)}" for s in ('satisfied', 'not_satisfied', 'unknown'))
                            st.markdown(f'#### {title}')
                            st.caption(f"{result['opportunity_count']} procedures/lots · {line}")
                            if label in output['deltas']:
                                delta = output['deltas'][label]
                                st.markdown(f"**Newly satisfied criteria:** {len(delta['criteria_newly_met'])} · **Still not satisfied:** {len(delta['criteria_still_unmet'])} · **Unknown:** {len(delta['criteria_still_unknown'])}")
                        conflicts = output['results'].get('Combined scenario', {}).get('conflicts', [])
                        for conflict in conflicts: st.warning(f"Conflicting values for {conflict['field']} in the combined scenario: {', '.join(conflict['scenario_names'])}. Conflicting values were treated as Unknown.")
    with question_tab:
        st.subheader('Question about the selected procedure')
        st.caption('Search runs only over documents linked to the selected procedure. Answer generation is optional; each citation is checked against retrieved pages.')
        question = st.text_input('Your question', key='flow_question', placeholder='What is the minimum annual turnover required?')
        with st.expander('Advanced search settings'):
            strategy = st.selectbox('Chunking strategy', ['fixed','section'], format_func=lambda x:'Fixed' if x=='fixed' else 'Section', key='flow_strategy')
            hybrid = st.checkbox('Hybrid search', True, key='flow_hybrid')
            parent = st.checkbox('Parent page context', True, key='flow_parent')
            focus = st.checkbox('Criterion and page focus', True, key='flow_focus', disabled=not parent)
            rerank = st.checkbox('Reranking', False, key='flow_rerank')
        search_signature = json.dumps([procedure_id, question.strip(), strategy, hybrid, parent, rerank, focus], ensure_ascii=False)
        if st.session_state.get('flow_search_signature') != search_signature:
            for key in ('flow_hits', 'flow_hits_query', 'flow_pre_rerank', 'flow_scope_skipped', 'flow_answer', 'flow_search_signature'):
                st.session_state.pop(key, None)
        if st.button('Search sources', key='flow_search', type='primary'):
            if not procedure_id:
                st.error('Select a procedure in step 2, Notice, first.')
            elif not question.strip(): st.error('Enter a question.')
            else:
                try:
                    from app.search_cache import get_search
                    with st.spinner('Searching sources…'):
                        hits = get_search().search(question, strategy=strategy, hybrid=hybrid, parent=parent, rerank=rerank, focus=focus, procedure_ids=[procedure_id])
                    st.session_state['flow_hits'] = hits
                    st.session_state['flow_pre_rerank'] = getattr(hits, 'pre_rerank', None)
                    st.session_state['flow_hits_query'] = question
                    st.session_state['flow_search_signature'] = search_signature
                    st.session_state['flow_scope_skipped'] = getattr(hits, 'scope_unknown_documents_skipped', 0)
                    st.session_state.pop('flow_answer', None)
                except (ImportError, OSError, RuntimeError) as exc: st.error(f'Search is unavailable: {exc}')
        hits = st.session_state.get('flow_hits', [])
        skipped = st.session_state.get('flow_scope_skipped', 0)
        if skipped: st.info(f'Skipped {skipped} documents with unknown scope metadata.')
        if hits:
            from core.generation.answer import document_names
            names = document_names()
            from app.flow_ui import render_rerank_comparison
            render_rerank_comparison(st, st.session_state.get('flow_pre_rerank'), hits, names)
            st.markdown(f'**{len(hits)} sources found**')
            for i, hit in enumerate(hits):
                doc = hit.get('document_name') or names.get(hit['document_id'], hit['document_id'][:12])
                with st.expander(f"{i+1}. {doc} · p.{hit['page']}", expanded=(i == 0)):
                    st.text(hit.get('context') or hit.get('text') or '')
            st.caption('Sources are search results within the selected procedure scope; they are not criterion decisions.')
            try:
                from core.models.local_model import DEFAULT_BASE
                from app.model_cache import demo_nf4, get_answer_model, get_model
                available = True
            except ImportError:
                available = False
            if not available:
                st.info('Local model dependencies are unavailable; showing sources only.')
            else:
                generate = st.checkbox('Generate an answer from these sources', key='flow_generate_answer')
                if not generate:
                    st.caption('Answer generation is optional; the model loads only when you click Generate answer.')
                else:
                    import os
                    scoped_only = os.environ.get('TENDERAI_SCOPED_ONLY') == '1'
                    direct = False if scoped_only else st.checkbox('Use the generative model directly', value=demo_nf4(), key='flow_direct_generator')
                    short = not scoped_only and st.checkbox('Generate short answer', value=demo_nf4(), key='flow_short_answer')
                    combined = st.checkbox('Experimental combined source answer (C+)', key='flow_combined')
                    prompt = ('advanced' if combined else st.radio('Prompt', ['advanced','advanced_v3','baseline'], format_func=lambda value: {'advanced':'Advanced (citations and uncertainty)', 'advanced_v3':'Condition-focused (experimental)', 'baseline':'Baseline'}[value], key='flow_prompt', horizontal=True))
                    if st.button('Generate answer', key='flow_generate'):
                        try:
                            with st.spinner('Loading the model and generating an answer. The first CPU run may take 1–3 minutes…'):
                                from app.live_scoped_qa import live_answer, display_result
                                scoped = None if direct else live_answer(conn, st.session_state.get('flow_hits_query', question), hits)
                                result = display_result(scoped, hits) if scoped is not None else None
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
                            if result.get('unsupported'):
                                st.warning('⛔ Could not verify this in the sources. The model output is not shown as an answer. Review the source pages.')
                                for passage in result.get('candidate_passages', []):
                                    st.caption(f"Relevant source candidate · {passage['document']} p.{passage['page']} · review required")
                                    st.text(passage['text'])
                            if result.get('insufficient'):
                                st.info('Insufficient evidence: the retrieved pages do not answer this question.')
                            if not combined:
                                from app.answer_panel import _answer_source_label
                                st.caption(_answer_source_label(generator_used))
                            if not result.get('unsupported') and not result.get('insufficient'):
                                from app.answer_panel import render_supported_answer
                                render_supported_answer(st, result, combined)
                            if result['uncertainty']: st.caption('Uncertainty: ' + result['uncertainty'])
                            if result['valid_citations']:
                                st.success('Citations matching sources: ' + ', '.join(f'{d} p.{p}' for d,p in result['valid_citations']))
                                if not result.get('unsupported'):
                                    for d, p in result['valid_citations']:
                                        match = next((h for h in hits[:5] if h.get('page') == p and (h.get('document_name') or names.get(h['document_id'], h['document_id'][:12])) == d), None)
                                        if match:
                                            with st.expander(f'Cited page: {d} p.{p}'):
                                                st.text(match.get('context') or match.get('text') or '')
                            if result['invalid_citations']: st.error('Citations not matching retrieved sources: ' + ', '.join(f'{d or "?"} p.{p}' for d,p in result['invalid_citations']))
                            st.caption('The model answer is not automatically verified; read the cited page.')
                        except (ImportError, OSError, ValueError, RuntimeError) as exc: st.error(f'Local model loading failed: {exc}')
        elif st.session_state.get('flow_hits_query'):
            st.info('No sources found within this procedure.')
