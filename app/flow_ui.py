"""Presentation helpers for the Flow page: labels, form-to-facts conversion, readable criteria.

Pure functions, no Streamlit import, so they can be unit-tested offline. Wording follows AGENTS.md:
results describe examined criteria; nothing here states eligibility or a chance of winning.
"""
from app.presentation_mode import show_details
from copy import deepcopy
from html import escape

from app.theme import table

STATUS = {
    'satisfied': 'Satisfied',
    'not_satisfied': 'Not satisfied',
    'unknown': 'Unknown',
    'not_applicable': 'Not applicable',
}

REVIEW = {
    'human_verified': 'Human reviewed',
    'summary_reviewed': 'Human-reviewed summary · rule pending',
    'machine_extracted': 'AI draft (not human reviewed)',
    'candidate': 'Candidate (not human reviewed)',
    'draft': 'Draft (not human reviewed)',
    'rejected': 'Rejected',
    'procedure_matched_lot_unverified': 'Procedure matched, lot unverified (not human reviewed)',
}

OPS = {'ge': '≥', 'gt': '>', 'le': '≤', 'lt': '<', 'eq': '=', 'contains': 'contains',
       'cefr_ge': '≥ CEFR'}

FIELD_LABELS = {
    'turnover_average': 'average annual turnover',
    'turnover_latest_year': 'latest-year turnover',
    'certifications': 'certifications',
    'similar_projects': 'number of similar projects',
    'staff_count': 'staff count',
    'experience_years': 'experience (years)',
    'language_level': 'language level',
    'data_location': 'data location',
    'gdpr_compliance': 'GDPR compliance',
    'warranty_months': 'warranty period (months)',
    'delivery_days': 'delivery period (days)',
}

# Company facts offered as form fields. Anything else stays editable in the advanced JSON box.
MONEY_FIELDS = ('turnover_average', 'turnover_latest_year')
COUNT_FIELDS = ('similar_projects', 'staff_count')
CURRENCIES = ('EUR', 'TRY', 'USD')


def status_label(status):
    return STATUS.get(status, 'Unknown')


def marked_status(status):
    color = {'satisfied': '#005A70', 'not_satisfied': '#943E32',
             'unknown': '#627380', 'not_applicable': '#A0AFB7'}.get(status, '#627380')
    return (f'<span style="white-space:nowrap"><span aria-hidden="true" style="color:{color}">'
            f'●</span> {status_label(status)}</span>')


def render_criteria(st, evaluated):
    counts = {s: sum(r['status'] == s for _, r in evaluated) for s in STATUS}
    st.html(' &nbsp;·&nbsp; '.join(f'{marked_status(s)} {n}' for s, n in counts.items()
                                  if n or s != 'not_applicable'))
    drafts = sum(is_draft(req.get('verification_status')) for req, _ in evaluated)
    if drafts:
        st.caption(f'{drafts} / {len(evaluated)} criteria await full rule review. Results for these criteria are provisional.')
        st.caption('Draft check applies the unreviewed rule to the company facts. It is not a decision.')
    rows = []
    for req, result in evaluated:
        cells = [escape(req['original_text'] or ''), marked_status(result['status'])]
        if drafts:
            cells.append(escape(draft_check(result.get('preview_status'))))
        cells.extend((escape(str(req.get('page') or 'Unknown')),
                      escape(review_label(req.get('verification_status')))))
        rows.append('<tr>' + ''.join(f'<td>{cell}</td>' for cell in cells) + '</tr>')
    widths = (42, 14, 19, 7, 18) if drafts else (52, 15, 9, 24)
    headings = ['Criterion', 'Status'] + (['Draft check'] if drafts else []) + ['Page', 'Review status']
    columns = ''.join(f'<col style="width:{width}%">' for width in widths)
    headers = ''.join(f'<th>{heading}</th>' for heading in headings)
    st.html(f'<table class="tenderai-table"><colgroup>{columns}</colgroup><thead><tr>{headers}'
            f'</tr></thead><tbody>{"".join(rows)}</tbody></table>')


def draft_check(preview_status):
    return f'{status_label(preview_status)} (not verified)' if preview_status else '—'


def preview_label(status):
    return {'satisfied': 'Expression only: Satisfied', 'not_satisfied': 'Expression only: Not satisfied',
            'unknown': 'Expression result unknown', 'not_applicable': 'Expression not applicable'}.get(status, 'Unknown')


def review_label(status):
    return REVIEW.get(status or '', f'{status} (not human reviewed)' if status else 'Unknown (not human reviewed)')


def render_review_context(st, requirement):
    """Show review scope on presentation screens without identifying the reviewer."""
    review = requirement.get('human_review') or requirement.get('summary_review')
    if not review:
        return
    st.caption('Human-reviewed summary · structured rule pending' if requirement.get('summary_review')
               else 'Human-reviewed rule')
    notes = review.get('notes') or ''
    if review.get('reviewer'):
        notes = notes.replace(review['reviewer'], '').strip()
    if notes:
        st.write(notes)


def is_draft(status):
    return status not in ('human_verified', 'rejected')


def reason_label(result, requirement, facts):
    """Explain a result in plain English from what is actually missing."""
    reason = result.get('reason')
    if reason == 'reviewed summary; structured rule pending':
        return 'The summary was reviewed. The full structured rule and its qualifiers still need review.'
    if reason == 'missing source evidence':
        return 'Source document, page, or quotation is missing; the result does not count as evidence.'
    if reason == 'invalid source expression':
        return 'The structured expression of the source criterion is invalid; review is required.'
    if reason == 'expression missing':
        return 'There is no structured condition for this criterion; it cannot be evaluated automatically.'
    if reason == 'source meaning not verified':
        return 'The full criterion and its match to the source await human review.'
    if reason == 'conflicting source expressions':
        return 'Different conditions are recorded for the same source; reconciliation is required.'
    if reason in ('unconfirmed document procedure', 'unconfirmed document lot'):
        return 'The document procedure or lot match is unverified.'
    if result.get('status') == 'unknown':
        fields = missing_fields(requirement.get('expression'), facts)
        if fields:
            return 'Missing company facts: ' + ', '.join(FIELD_LABELS.get(f, f) for f in fields) + '.'
        return 'Company facts could not be compared with the criterion (unit, currency, or format mismatch).'
    note = {'satisfied': 'The entered company facts satisfy the condition.',
            'not_satisfied': 'The entered company facts do not satisfy the condition.',
            'not_applicable': 'This criterion does not apply within the selected scope.'}.get(result.get('status'), '')
    if result.get('provisional'):
        note += ' This result is provisional: human review of the criterion source and meaning is pending.'
    return note.strip()


def expression_fields(expr):
    if not isinstance(expr, dict):
        return []
    if expr.get('op') in ('and', 'or'):
        return [f for child in expr.get('args', []) for f in expression_fields(child)]
    return [expr['field']] if expr.get('field') else []


def fact_template(expr):
    """Show the input shape for a reviewed rule without supplying evidence."""
    if not isinstance(expr, dict):
        return {}
    if expr.get('op') in ('and', 'or'):
        template = {}
        for child in expr.get('args', []):
            template.update(fact_template(child))
        return template
    field = expr.get('field')
    if not field or expr.get('applicable') is False:
        return {}
    fact = {'value': None}
    for key in ('unit', 'currency', 'target', 'role', 'language', 'domain', 'window_years',
                'priority', 'insurance_type', 'criterion', 'leading_role'):
        if expr.get(key) is not None:
            fact[key] = expr[key]
    if expr.get('requires_reviewed_evidence'):
        fact.update(evidence_reviewed=False, evidence='')
    return {field: fact}


def missing_fields(expr, facts):
    seen = []
    for field in expression_fields(expr):
        fact = (facts or {}).get(field)
        if (not isinstance(fact, dict) or fact.get('value') is None) and field not in seen:
            seen.append(field)
    return seen


def _number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'{value:,.0f}' if float(value).is_integer() else f'{value:,}'
    return str(value)


def describe_expression(expr):
    """Average annual turnover > 650,000 EUR (2 years) OR latest-year turnover > 650,000 EUR."""
    if not isinstance(expr, dict):
        return 'No structured condition'
    if expr.get('op') in ('and', 'or'):
        joiner = ' AND ' if expr['op'] == 'and' else ' OR '
        parts = [describe_expression(child) for child in expr.get('args', [])]
        return joiner.join(f'({p})' if (' AND ' in p or ' OR ' in p) else p for p in parts) or 'Empty condition'
    text = f"{FIELD_LABELS.get(expr.get('field'), expr.get('field'))} {OPS.get(expr.get('op'), expr.get('op'))} {_number(expr.get('value'))}"
    if expr.get('currency'):
        text += f" {expr['currency']}"
    extras = []
    if expr.get('window_years'):
        extras.append(f"{expr['window_years']} years")
    if expr.get('role'):
        extras.append(f"role: {expr['role']}")
    if expr.get('language'):
        extras.append(f"language: {expr['language']}")
    if expr.get('criterion'):
        extras.append(f"scope: {expr['criterion']}")
    if expr.get('requires_reviewed_evidence'):
        extras.append('reviewed evidence required')
    if expr.get('applicable') is False:
        extras.append('optional recommendation')
    if expr.get('equivalent_accepted'):
        extras.append('equivalent accepted')
    return text + (f" ({', '.join(extras)})" if extras else '')


def form_defaults(facts):
    """Form values shown for a saved profile (None = not set)."""
    facts = facts or {}
    out = {}
    currency = 'EUR'
    for field in MONEY_FIELDS:
        fact = facts.get(field)
        value = fact.get('value') if isinstance(fact, dict) else None
        out[field] = float(value) if type(value) in (int, float) else None
        if isinstance(fact, dict) and fact.get('currency'):
            currency = fact['currency']
    out['currency'] = currency
    for field in COUNT_FIELDS:
        fact = facts.get(field)
        value = fact.get('value') if isinstance(fact, dict) else None
        out[field] = int(value) if type(value) is int or (type(value) is float and value.is_integer()) else None
    certs = (facts.get('certifications') or {}).get('value') if isinstance(facts.get('certifications'), dict) else None
    out['certifications'] = ', '.join(certs) if isinstance(certs, (list, tuple)) else ''
    return out


def facts_from_form(base, values, defaults):
    """Apply only the form fields the user changed on top of ``base`` (the advanced JSON).

    A field set back to empty removes that fact. Untouched fields leave ``base`` as it is, so the JSON
    box stays the source of truth for everything the form does not cover.
    """
    facts = deepcopy(base or {})
    currency_changed = values.get('currency') != defaults.get('currency')
    for field in MONEY_FIELDS:
        if values.get(field) != defaults.get(field) or (currency_changed and values.get(field) is not None):
            if values.get(field) is None:
                facts.pop(field, None)
            else:
                facts[field] = {'value': values[field], 'currency': values.get('currency') or 'EUR'}
                if field == 'turnover_average':
                    facts[field]['window_years'] = 2
    for field in COUNT_FIELDS:
        if values.get(field) != defaults.get(field):
            if values.get(field) is None:
                facts.pop(field, None)
            else:
                facts[field] = {'value': int(values[field])}
    if (values.get('certifications') or '') != (defaults.get('certifications') or ''):
        certs = [c.strip() for c in (values.get('certifications') or '').split(',') if c.strip()]
        if certs:
            facts['certifications'] = {'value': certs}
        else:
            facts.pop('certifications', None)
    return facts


def scenario_rows(growth, procedure_id=None):
    """One row per examined criterion: baseline status and each scenario's status, marking changes."""
    results = growth.get('results', {})
    labels = [l for l in results if not (l == 'Combined scenario' and len(results) <= 3)]  # one scenario: combined = that scenario
    if 'Baseline' not in results:
        return []
    by_label = {}
    previews = {}
    for label in labels:
        for op in results[label]['opportunities']:
            if procedure_id and op['procedure_id'] != procedure_id:
                continue
            for req in op['requirements']:
                by_label.setdefault(req['id'], {'text': req['text'], 'procedure': op['procedure_id'],
                                                'page': (req.get('provenance') or {}).get('page')})[label] = req['status']
                if req.get('preview_status'):
                    previews.setdefault(req['id'], {})[label] = req['preview_status']
    rows = []
    for req_id, item in by_label.items():
        base = item.get('Baseline')
        row = {'Criterion': item['text'], 'Procedure': item['procedure'], 'Page': item['page'] or 'Unknown',
               'Current status': status_label(base)}
        if req_id in previews:
            for label, preview in previews[req_id].items():
                title = 'Current' if label == 'Baseline' else ('Combined' if label == 'Combined scenario' else label)
                row[f'{title} · draft preview'] = 'Draft check: ' + draft_check(preview)
        changed = False
        for label in labels[1:]:
            status = item.get(label)
            column = 'Combined scenario' if label == 'Combined scenario' else label
            row[column] = status_label(status)
            changed = changed or status != base
        row['Changed'] = 'Yes' if changed else ''
        rows.append(row)
    rows.sort(key=lambda r: (r['Changed'] != 'Yes', r['Procedure'], str(r['Page'])))
    if len({r['Procedure'] for r in rows}) == 1:
        for r in rows:
            del r['Procedure']
    return rows


def render_scenarios(st, output):
    """Show verified status and provisional expressions separately in the same row."""
    rows = scenario_rows(output)
    labels = [name for name in output['results'] if name != 'Baseline'
              and (name != 'Combined scenario' or len(output['results']) > 3)]
    changed, unchanged = [], []
    for row in rows:
        criterion = row['Criterion']
        if 'Procedure' in row:
            criterion = f"{row['Procedure']}\n{criterion}"
        current = row['Current status']
        preview = row.get('Current · draft preview')
        before = current + ('\n' + preview if preview else '')
        for name in labels or [None]:
            title = 'Combined' if name == 'Combined scenario' else name
            proposed = row.get(f'{title} · draft preview') if name else preview
            after = row[name] + ('\n' + proposed if proposed else '') if name else '—'
            dest = changed if name and before != after else unchanged
            dest.append((criterion, before, (name + '\n' if len(labels) > 1 else '') + after, row['Page']))
    headings = ('Criterion', 'Now', 'With scenario', 'Page')
    if changed:
        table(st, headings, changed, widths=(46, 23, 23, 8))
    elif labels:
        st.caption('No examined criteria changed.')
    if unchanged:
        with st.expander('Unchanged criteria' if labels else 'Current criteria'):
            table(st, headings, unchanged, widths=(46, 23, 23, 8))
    if show_details():
        with st.expander('Details · status counts and draft previews'):
            for name in ['Baseline', *labels]:
                result = output['results'][name]
                counts = {s: sum(op['counts'].get(s, 0) for op in result['opportunities']) for s in STATUS}
                st.write(name, '·', result['opportunity_count'], 'procedures/lots')
                st.caption(' · '.join(f'{status_label(s)} {n}' for s, n in counts.items()))
                if name in output['deltas']:
                    delta = output['deltas'][name]
                    st.markdown(f"**Newly satisfied criteria:** {len(delta['criteria_newly_met'])} · **Still not satisfied:** {len(delta['criteria_still_unmet'])} · **Unknown:** {len(delta['criteria_still_unknown'])}")
            if rows:
                st.dataframe(rows, width='stretch', hide_index=True)
    for conflict in output['results'].get('Combined scenario', {}).get('conflicts', []):
        st.warning(f"Conflicting values for {conflict['field']} in the combined scenario: {', '.join(conflict['scenario_names'])}. Conflicting values were treated as Unknown.")


def rerank_comparison_rows(before, after, names):
    """Build paired ranking rows and show how each after-hit moved."""
    def label(hit):
        document_id = hit['document_id']
        return names.get(document_id, document_id[:12])

    before = list(before or [])
    after = list(after or [])
    before_ranks = {(hit['document_id'], int(hit['page'])): i + 1
                    for i, hit in enumerate(before)}
    after_ranks = {(hit['document_id'], int(hit['page'])): i + 1
                   for i, hit in enumerate(after)}
    # The "after" column is the score that orders the final list: the fused score when the
    # search fused the reranker with the search rank, otherwise the reranker or search score.
    fused = any(hit.get('fused_score') is not None for hit in after)
    after_score = 'After reranking · fused score' if fused else 'After reranking · score'
    rows = []
    for index in range(max(len(before), len(after))):
        old = before[index] if index < len(before) else None
        new = after[index] if index < len(after) else None
        key = ((new or old)['document_id'], int((new or old)['page']))
        prior_rank = before_ranks.get(key)
        current_rank = after_ranks.get(key)
        if new:
            value = new.get('fused_score') if fused else new.get('rerank_score')
            if value is None:
                value = new['retrieval_score']
            new_score = round(float(value), 4)
        else:
            new_score = '—'
        rows.append({
            'Before reranking · rank': index + 1 if old else '—',
            'Before reranking · document': label(old) if old else '—',
            'Before reranking · page': old['page'] if old else '—',
            'Before reranking · search score': round(float(old['retrieval_score']), 4) if old else '—',
            'After reranking · rank': index + 1 if new else '—',
            'After reranking · document': label(new) if new else '—',
            'After reranking · page': new['page'] if new else '—',
            after_score: new_score,
            'Rank change': (f'{prior_rank - current_rank:+d}' if prior_rank and current_rank else '—'),
        })
    return rows


def render_rerank_comparison(st, before, after, names):
    if before is None:
        return
    with st.expander('Before and after reranking'):
        # A page can occur more than once in chunk search. Pair occurrences in rank order.
        remaining = list(enumerate(after, 1))
        rows = []
        for rank, old in enumerate(before, 1):
            match = next(((n, h) for n, h in remaining
                          if (h['document_id'], h['page']) ==
                             (old['document_id'], old['page'])), None)
            if match:
                remaining.remove(match)
            new = match[0] if match else None
            change = 'Left the list' if not new else ('Same' if new == rank else f'{rank - new:+d}')
            rows.append((rank, names.get(old['document_id']) or old.get('document_name') or 'Document',
                         old['page'], new or '—', change))
        for rank, hit in remaining:
            rows.append(('—', names.get(hit['document_id']) or hit.get('document_name') or 'Document',
                         hit['page'], rank, 'New'))
        table(st, ('Rank before', 'Document', 'Page', 'Rank after', 'Change'), rows,
              widths=(15, 43, 9, 14, 19))
        if show_details():
            with st.expander('Details · search scores'):
                st.dataframe(rerank_comparison_rows(before, after, names), width='stretch', hide_index=True)
