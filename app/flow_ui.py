"""Presentation helpers for the Akış page: Turkish labels, form <-> facts, readable criteria.

Pure functions, no Streamlit import, so they can be unit-tested offline. Wording follows AGENTS.md:
results describe examined criteria; nothing here states eligibility or a chance of winning.
"""
from copy import deepcopy

STATUS = {
    'satisfied': ('🟢', 'Karşılanıyor'),
    'not_satisfied': ('🔴', 'Karşılanmıyor'),
    'unknown': ('⚪', 'Bilinmiyor'),
    'not_applicable': ('➖', 'Uygulanmaz'),
}

REVIEW = {
    'human_verified': 'İnsan onaylı',
    'machine_extracted': 'Yapay zekâ taslağı (incelenmemiş)',
    'candidate': 'Aday (incelenmemiş)',
    'draft': 'Taslak (incelenmemiş)',
    'rejected': 'Reddedildi',
}

OPS = {'ge': '≥', 'gt': '>', 'le': '≤', 'lt': '<', 'eq': '=', 'contains': 'içerir'}

FIELD_LABELS = {
    'turnover_average': 'ortalama yıllık ciro',
    'turnover_latest_year': 'son yıl cirosu',
    'certifications': 'sertifikalar',
    'similar_projects': 'benzer proje sayısı',
    'staff_count': 'personel sayısı',
    'experience_years': 'deneyim (yıl)',
    'language_level': 'dil seviyesi',
    'data_location': 'veri konumu',
    'gdpr_compliance': 'GDPR uyumu',
    'warranty_months': 'garanti süresi (ay)',
    'delivery_days': 'teslim süresi (gün)',
}

# Company facts offered as form fields. Anything else stays editable in the advanced JSON box.
MONEY_FIELDS = ('turnover_average', 'turnover_latest_year')
COUNT_FIELDS = ('similar_projects', 'staff_count')
CURRENCIES = ('EUR', 'TRY', 'USD')


def status_label(status):
    icon, text = STATUS.get(status, ('⚪', status or 'Bilinmiyor'))
    return f'{icon} {text}'


def preview_label(status):
    return {'satisfied': 'İfade hesabı olumlu', 'not_satisfied': 'İfade hesabı olumsuz',
            'unknown': 'İfade hesabı belirsiz', 'not_applicable': 'İfade uygulanamaz'}.get(status, 'Belirsiz')


def review_label(status):
    return REVIEW.get(status or '', f'{status} (incelenmemiş)' if status else 'Bilinmiyor (incelenmemiş)')


def is_draft(status):
    return status != 'human_verified'


def reason_label(result, requirement, facts):
    """Explain a result in plain Turkish from what is actually missing."""
    reason = result.get('reason')
    if reason == 'missing source evidence':
        return 'Kaynak belge, sayfa veya alıntı eksik; sonuç kanıt sayılmaz.'
    if reason == 'invalid source expression':
        return 'Kaynak koşulunun yapılandırılmış ifadesi geçersiz; inceleme gerekiyor.'
    if reason == 'expression missing':
        return 'Bu şart için yapılandırılmış koşul yok; otomatik değerlendirilemez.'
    if reason == 'source meaning not verified':
        return 'Şartın tamamı ve kaynakla eşleşmesi insan incelemesi bekliyor.'
    if reason == 'conflicting source expressions':
        return 'Aynı kaynak için farklı koşullar kayıtlı; uzlaştırma gerekiyor.'
    if reason in ('unconfirmed document procedure', 'unconfirmed document lot'):
        return 'Belgenin prosedür veya lot eşleşmesi doğrulanmadı.'
    if result.get('status') == 'unknown':
        fields = missing_fields(requirement.get('expression'), facts)
        if fields:
            return 'Şirket bilgisi eksik: ' + ', '.join(FIELD_LABELS.get(f, f) for f in fields) + '.'
        return 'Şirket bilgisi şartla karşılaştırılamadı (birim, para birimi veya biçim uyuşmuyor).'
    note = {'satisfied': 'Girilen şirket bilgisi koşulu karşılıyor.',
            'not_satisfied': 'Girilen şirket bilgisi koşulu karşılamıyor.',
            'not_applicable': 'Bu şart seçilen kapsamda uygulanmıyor.'}.get(result.get('status'), '')
    if result.get('provisional'):
        note += ' Sonuç geçicidir: şartın kaynağı ve anlamı insan incelemesi bekliyor.'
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
        return f'{value:,.0f}'.replace(',', '.') if float(value).is_integer() else str(value)
    return str(value)


def describe_expression(expr):
    """'ortalama yıllık ciro > 650.000 EUR (2 yıl) VEYA son yıl cirosu > 650.000 EUR'."""
    if not isinstance(expr, dict):
        return 'yapılandırılmış koşul yok'
    if expr.get('op') in ('and', 'or'):
        joiner = ' VE ' if expr['op'] == 'and' else ' VEYA '
        parts = [describe_expression(child) for child in expr.get('args', [])]
        return joiner.join(f'({p})' if (' VE ' in p or ' VEYA ' in p) else p for p in parts) or 'boş koşul'
    text = f"{FIELD_LABELS.get(expr.get('field'), expr.get('field'))} {OPS.get(expr.get('op'), expr.get('op'))} {_number(expr.get('value'))}"
    if expr.get('currency'):
        text += f" {expr['currency']}"
    extras = []
    if expr.get('window_years'):
        extras.append(f"{expr['window_years']} yıl")
    if expr.get('role'):
        extras.append(f"rol: {expr['role']}")
    if expr.get('equivalent_accepted'):
        extras.append('eşdeğeri kabul')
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
        row = {'şart': item['text'], 'prosedür': item['procedure'], 'sayfa': item['page'] or 'bilinmiyor',
               'Mevcut durum': status_label(base)}
        if req_id in previews:
            for label, preview in previews[req_id].items():
                title = 'Mevcut' if label == 'Baseline' else ('Birleşik' if label == 'Combined scenario' else label)
                row[f'{title} · taslak hesap'] = preview_label(preview) + ' (doğrulanmadı)'
        changed = False
        for label in labels[1:]:
            status = item.get(label)
            column = 'Birleşik senaryo' if label == 'Combined scenario' else label
            row[column] = status_label(status) + (' ⬆' if status == 'satisfied' and base != 'satisfied' else '')
            changed = changed or status != base
        row['değişti'] = 'Evet' if changed else ''
        rows.append(row)
    rows.sort(key=lambda r: (r['değişti'] != 'Evet', r['prosedür'], str(r['sayfa'])))
    if len({r['prosedür'] for r in rows}) == 1:
        for r in rows:
            del r['prosedür']
    return rows
