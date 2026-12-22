"""Presentation helpers for the Flow page: labels, form-to-facts conversion, readable criteria.

Pure functions, no Streamlit import, so they can be unit-tested offline. Wording follows AGENTS.md:
results describe examined criteria; nothing here states eligibility or a chance of winning.
"""
from copy import deepcopy

STATUS = {
    'satisfied': ('🟢', 'Satisfied'),
    'not_satisfied': ('🔴', 'Not satisfied'),
    'unknown': ('⚪', 'Unknown'),
    'not_applicable': ('➖', 'Not applicable'),
}

REVIEW = {
    'human_verified': 'Human reviewed',
    'machine_extracted': 'AI draft (not human reviewed)',
    'candidate': 'Candidate (not human reviewed)',
    'draft': 'Draft (not human reviewed)',
    'rejected': 'Rejected',
}

OPS = {'ge': '≥', 'gt': '>', 'le': '≤', 'lt': '<', 'eq': '=', 'contains': 'contains'}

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
    icon, text = STATUS.get(status, ('⚪', status or 'Unknown'))
    return f'{icon} {text}'


def preview_label(status):
    return {'satisfied': 'Expression only: Satisfied', 'not_satisfied': 'Expression only: Not satisfied',
            'unknown': 'Expression result unknown', 'not_applicable': 'Expression not applicable'}.get(status, 'Unknown')


def review_label(status):
    return REVIEW.get(status or '', f'{status} (not human reviewed)' if status else 'Unknown (not human reviewed)')


def is_draft(status):
    return status != 'human_verified'


def reason_label(result, requirement, facts):
    """Explain a result in plain English from what is actually missing."""
    reason = result.get('reason')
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
        out[field] = fact.get('value') if isinstance(fact, dict) and isinstance(fact.get('value'), (int, float)) else None
        if isinstance(fact, dict) and fact.get('currency'):
            currency = fact['currency']
    out['currency'] = currency
    for field in COUNT_FIELDS:
        fact = facts.get(field)
        out[field] = fact.get('value') if isinstance(fact, dict) and isinstance(fact.get('value'), (int, float)) else None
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
                row[f'{title} · draft preview'] = preview_label(preview) + ' (not verified)'
        changed = False
        for label in labels[1:]:
            status = item.get(label)
            column = 'Combined scenario' if label == 'Combined scenario' else label
            row[column] = status_label(status) + (' ⬆' if status == 'satisfied' and base != 'satisfied' else '')
            changed = changed or status != base
        row['Changed'] = 'Yes' if changed else ''
        rows.append(row)
    rows.sort(key=lambda r: (r['Changed'] != 'Yes', r['Procedure'], str(r['Page'])))
    if len({r['Procedure'] for r in rows}) == 1:
        for r in rows:
            del r['Procedure']
    return rows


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
    rows = []
    for index in range(max(len(before), len(after))):
        old = before[index] if index < len(before) else None
        new = after[index] if index < len(after) else None
        key = ((new or old)['document_id'], int((new or old)['page']))
        prior_rank = before_ranks.get(key)
        current_rank = after_ranks.get(key)
        rows.append({
            'Before reranking · rank': index + 1 if old else '—',
            'Before reranking · document': label(old) if old else '—',
            'Before reranking · page': old['page'] if old else '—',
            'Before reranking · score': round(float(old['retrieval_score']), 4) if old else '—',
            'After reranking · rank': index + 1 if new else '—',
            'After reranking · document': label(new) if new else '—',
            'After reranking · page': new['page'] if new else '—',
            'After reranking · score': round(float(new.get('rerank_score') if new.get('rerank_score') is not None
                                                              else new['retrieval_score']), 4) if new else '—',
            'Rank change': (f'{prior_rank - current_rank:+d}' if prior_rank and current_rank else '—'),
        })
    return rows


def render_rerank_comparison(st, before, after, names):
    if before is None:
        return
    st.caption('Before and after reranking')
    st.dataframe(rerank_comparison_rows(before, after, names), use_container_width=True, hide_index=True)
