"""Turkish, plain-language review of unreviewed UK model suggestions."""
import hashlib
import html
import json
from pathlib import Path
from urllib.parse import urlencode

FIELDS_TR = {
    'turnover_latest_year': 'son yıl cirosu', 'turnover_average': 'ortalama ciro',
    'specific_turnover_average': 'belirtilen alandaki ortalama ciro', 'net_equity': 'net öz kaynak',
    'current_ratio': 'dönen varlıkların kısa vadeli yükümlülüklere oranı',
    'insurance_cover': 'sigorta teminatı', 'similar_projects': 'benzer proje sayısı',
    'employees_average': 'ortalama çalışan sayısı', 'staff_count': 'personel sayısı',
    'experience_years': 'deneyim yılı', 'degree_level': 'eğitim derecesi', 'language_level': 'dil seviyesi',
    'certifications': 'sertifikalar', 'staff_certifications': 'personel sertifikaları',
    'security_clearance': 'güvenlik izni', 'trade_register': 'ticaret siciline kayıt',
    'exclusion_declaration': 'ihale dışı bırakılma beyanı', 'gdpr_compliance': 'GDPR uyumu',
    'data_location': 'veri konumu', 'availability_percent': 'erişilebilirlik yüzdesi',
    'response_time_hours': 'yanıt süresi (saat)', 'resolution_time_hours': 'çözüm süresi (saat)',
    'wcag_level': 'WCAG seviyesi', 'delivery_days': 'teslim süresi (gün)',
    'warranty_months': 'garanti süresi (ay)', 'award_weight_percent': 'değerlendirme ağırlığı (%)',
}
OPS_TR = {'ge': 'en az', 'gt': 'daha fazla', 'le': 'en fazla', 'lt': 'daha az',
          'eq': 'eşit', 'contains': 'içerir'}
SCOPES_TR = {'company': 'şirket', 'staff': 'personel', 'product': 'ürün', 'consortium': 'konsorsiyum',
             'contract': 'sözleşme', 'unknown': 'belirsiz kapsam'}
TYPES_TR = {'financial_turnover': 'ciro', 'financial_ratio': 'mali oran', 'insurance': 'sigorta',
            'past_projects': 'geçmiş projeler', 'staff_experience': 'personel deneyimi',
            'staff_qualification': 'personel niteliği', 'staff_language': 'dil',
            'team_composition': 'ekip yapısı', 'certification': 'sertifika', 'legal_status': 'hukuki durum',
            'security_clearance': 'güvenlik izni', 'data_protection': 'veri koruma',
            'service_level': 'hizmet seviyesi', 'technical_specification': 'teknik şart',
            'award_criterion': 'değerlendirme ölçütü', 'other': 'diğer'}
ATTRS_TR = {'currency': 'para birimi', 'window_years': 'dönem (yıl)', 'domain': 'alan',
            'min_contract_value': 'asgari sözleşme değeri', 'leading_role': 'lider rol', 'role': 'rol',
            'language': 'dil', 'equivalent_accepted': 'eşdeğer kabulü', 'insurance_type': 'sigorta türü',
            'priority': 'öncelik', 'criterion': 'ölçüt'}


def value_tr(value):
    return 'evet' if value is True else 'hayır' if value is False else str(value)


def expression_tr(expr):
    if not isinstance(expr, dict):
        return 'Koşul belirtilmemiş.'
    op = expr.get('op')
    if op in ('and', 'or'):
        joiner = ' VE ' if op == 'and' else ' VEYA '
        return '(' + joiner.join(expression_tr(x) for x in expr.get('args', [])) + ')'
    if op == 'not':
        return 'Şu koşul sağlanmamalı: ' + expression_tr(expr.get('arg'))
    field = FIELDS_TR.get(expr.get('field'), 'belirtilen alan')
    value = value_tr(expr.get('value'))
    phrase = f'{field}: {value}' if op == 'eq' and isinstance(expr.get('value'), bool) else (
        f'{field}: {OPS_TR.get(op, "belirtilen karşılaştırma")} {value}')
    attrs = [f'{ATTRS_TR.get(k, k)}: {value_tr(v)}' for k, v in expr.items() if k not in ('op', 'field', 'value')]
    return phrase + (f' ({", ".join(attrs)})' if attrs else '')


def interpretation(candidate):
    targets = candidate.get('targets') or []
    if not targets:
        return ['Model açık bir koşul öneremedi.']
    lines = []
    for entry in targets:
        target = entry['target']
        requirement = {'mandatory': 'zorunlu', 'optional': 'isteğe bağlı', 'unclear': 'belirsiz'}.get(target.get('mandatory'), 'belirsiz')
        lines.append(f'{TYPES_TR.get(target.get("type"), "koşul")} · '
                     f'{SCOPES_TR.get(target.get("scope"), "belirsiz kapsam")} · {requirement}: '
                     f'{expression_tr(target.get("expression"))}.')
    return lines


def load_translations(path, rows):
    if not path or not Path(path).is_file():
        return {}
    result = {}
    for line in Path(path).read_text(encoding='utf8').splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        ident = item.get('id')
        if ident not in rows or ident in result:
            continue
        digest = hashlib.sha256(rows[ident]['excerpt'].encode()).hexdigest()
        if (item.get('source_text_sha256') == digest and item.get('language') == 'tr'
                and item.get('status') == 'ai_translation_unreviewed'
                and isinstance(item.get('translation_tr'), str) and item['translation_tr'].strip()):
            result[ident] = item['translation_tr']
    return result


def render_page(rows, ident, feedback, legacy, token, translations):
    esc = lambda value: html.escape(str(value or ''), quote=True)
    ids = list(rows)
    index = ids.index(ident)
    row = rows[ident]
    count = sum(bool(feedback.get(i)) for i in ids)
    prior = feedback.get(ident) or {}
    lines = interpretation(row['candidate'])
    model = ''.join(f'<li>{esc(line)}</li>' for line in lines)
    translation = translations.get(ident, 'Türkçe çeviri henüz mevcut değil.')
    nav = f'<a href="/?{urlencode({"id": ids[index-1]})}">← Önceki</a>' if index else ''
    previous = {'yes': 'Evet doğru', 'no': 'Hayır yanlış', 'unsure': 'Emin değilim', 'edited': 'Düzenlendi'}.get(prior.get('answer'), 'Henüz yanıtlanmadı')
    correction = prior.get('note') if prior.get('answer') == 'edited' else '\n'.join(lines)
    source = row['uk_source']
    legacy_note = f'<p>Önceki kayıtlı karar: {esc(legacy)}. Korunuyor.</p>' if legacy else ''
    return f'''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Türkçe kaynak incelemesi</title><style>
    body{{font:17px system-ui;max-width:900px;margin:2rem auto;padding:0 1rem;color:#172331;background:#f7f9fc}}
    section,details{{background:white;border:1px solid #d6dce5;border-radius:10px;padding:1rem;margin:1rem 0}}
    button{{font:inherit;padding:.7rem 1rem;margin:.25rem;border:1px solid #9aa9bc;border-radius:7px;cursor:pointer;background:white}}
    button:first-of-type{{background:#176b48;color:white}} textarea{{width:100%;box-sizing:border-box;font:inherit}}
    pre,li,p{{white-space:pre-wrap;overflow-wrap:anywhere}} pre{{font:inherit}} a{{color:#185c9b}} progress{{width:100%}}
    </style><h1>Kaynak incelemesi</h1><p>Örnek {index+1}/{len(ids)} · Yanıtlanan {count}/{len(ids)}</p>
    <progress value="{count}" max="{len(ids)}"></progress><p>{nav} · <a href="/complete">İlerleme özeti</a></p>
    <section><h2>1. İngilizce kaynak</h2><pre>{esc(row['excerpt'])}</pre>
    <p><a href="{esc(source['record_url'])}" target="_blank" rel="noopener noreferrer">Kaynak kaydını aç</a></p></section>
    <section><h2>2. Türkçe çeviri</h2><p>{esc(translation)}</p><small>Yapay zekâ çevirisi, henüz insan tarafından doğrulanmadı.</small></section>
    <section><h2>3. Modelin yorumu</h2><ul>{model}</ul>
    <p>Bu öneri kısmi olabilir. Kaynakla karşılaştırın, eksik koşulları göz önünde bulundurun.</p>
    <p>Son geri bildirim: {previous}</p>{legacy_note}</section>
    <section><h2>Modelin yorumu doğru mu?</h2><form method="post" action="/feedback">
    <input type="hidden" name="token" value="{esc(token)}"><input type="hidden" name="id" value="{esc(ident)}">
    <input type="hidden" name="revision" value="{prior.get('revision', 0)}">
    <button name="answer" value="yes">Evet doğru</button>
    <button name="answer" value="no">Hayır yanlış</button>
    <button name="answer" value="unsure">Emin değilim</button>
    <details><summary>Düzenle</summary><label>Doğru yorum nasıl olmalı?
    <textarea name="note" rows="5">{esc(correction)}</textarea></label>
    <button name="answer" value="edited">Düzeltmeyi kaydet ve ilerle</button></details></form>
    <p>Seçiminiz yerelde kaydedilir ve sonraki yanıtsız örnek açılır. Eğitim onayı verilmez.</p></section></html>'''


def summary_page(rows, feedback):
    esc = lambda value: html.escape(str(value), quote=True)
    count = sum(i in feedback for i in rows)
    remaining = next((i for i in rows if i not in feedback), None)
    links = ''.join(f'<li><a href="/?{urlencode({"id": i})}">Örnek {n}</a> · '
                    f'{esc({"yes":"Evet doğru","no":"Hayır yanlış","unsure":"Emin değilim","edited":"Düzenlendi"}.get((feedback.get(i) or {}).get("answer"), "Yanıtlanmadı"))}</li>'
                    for n, i in enumerate(rows, 1))
    next_link = f'<a href="/?{urlencode({"id": remaining})}">İncelemeye devam et</a>' if remaining else 'Tüm örneklere geri bildirim verildi.'
    return f'''<!doctype html><html lang="tr"><meta charset="utf-8"><title>İlerleme</title>
    <h1>İnceleme özeti</h1><p>Yanıtlanan {count}/{len(rows)}</p><p>{next_link}</p>
    <p>Geri bildirimler yerelde saklanır. Eğitim onayı verilmedi.</p><ol>{links}</ol></html>'''
