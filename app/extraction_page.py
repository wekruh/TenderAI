"""Streamlit page: fine-tuned requirement extraction -> schema check -> facts -> deterministic assessment."""
import json
import pathlib

from app.flow_ui import preview_label
from core.extraction.model_extractor import DEFAULT_ADAPTER, DEFAULT_BASE, assess_extracted, required_facts, comparison_warnings

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATUS_TR = {'satisfied': 'Karşılıyor', 'not_satisfied': 'Karşılamıyor', 'unknown': 'Bilinmiyor (kanıt eksik)', 'not_applicable': 'Uygulanmaz'}


def examples():
    path = ROOT / 'data/finetune/test_real.jsonl'
    out = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            meta = row['metadata']
            text = row['messages'][1]['content'].split('\n', 1)[-1]
            out[f"{meta['id']} — {meta['document']} s.{meta['page']}"] = (text, meta)
    return out


def _extractor(st, base, adapter):
    from app.model_cache import get_model
    from core.extraction.model_extractor import RequirementExtractor
    return RequirementExtractor(model=get_model(base, adapter))


def _fact_input(st, fact, idx):
    label = fact['key'] + (f" ({fact['currency']})" if fact.get('currency') else '')
    kind = fact['kind']
    if kind == 'bool':
        choice = st.selectbox(label, ['bilinmiyor', 'evet', 'hayır'], key=f'fact{idx}')
        return None if choice == 'bilinmiyor' else choice == 'evet'
    raw = st.text_input(label + (' — virgülle ayırın' if kind == 'list' else ''), key=f'fact{idx}',
                        placeholder='boş bırakılırsa bilinmiyor')
    if not raw.strip():
        return None
    if kind == 'list':
        return [x.strip() for x in raw.split(',') if x.strip()]
    if kind == 'number':
        try:
            return float(raw.replace(',', '.')) if '.' in raw or ',' in raw else int(raw)
        except ValueError:
            st.error(f'{label}: sayı girin')
            return None
    return raw.strip()


def render(st):
    st.caption('Model yalnızca yapı önerir. Çıktı şema kontrolünden geçer; uygunluk sonucunu deterministik karar motoru, '
               'sizin girdiğiniz şirket bilgileriyle verir. Eksik bilgi "bilinmiyor" kalır. Sonuç insan onaylı değildir.')
    with st.expander('Model ayarları'):
        base = st.text_input('Base model', DEFAULT_BASE)
        adapter = st.text_input('Adaptör klasörü', DEFAULT_ADAPTER)
        compare = st.checkbox('Base model ile karşılaştır', value=True)
        if not pathlib.Path(adapter, 'adapter_config.json').exists():
            st.warning('Adaptör bulunamadı: Kaggle çıktısındaki adapter/ klasörünü buraya koyun (models/tenderai-adapter).')
    ex = examples()
    pick = st.selectbox('Örnek (gerçek şartname alıntıları)', ['— kendi metnim —'] + list(ex))
    source = {'document_id': 'user_input', 'page': 0}
    default = ''
    if pick in ex:
        default, meta = ex[pick]
        source = {'document_id': meta['document'], 'page': meta['page']}
    text = st.text_area('Şartname alıntısı', default, height=120)
    if st.button('Şartı çıkar') and text.strip():
        try:
            model = _extractor(st, base, adapter)
        except ImportError:
            st.error('Model bağımlılıkları yok: pip install -r requirements-model.txt')
            return
        except OSError as e:
            st.error(f'Model yüklenemedi: {e}')
            return
        runs = [model.extract(text, use_adapter=True)]
        if compare and model.has_adapter:
            runs.append(model.extract(text, use_adapter=False))
        st.session_state['extraction'] = {'text': text, 'runs': runs, 'source': {**source, 'original_text': text}}
    state = st.session_state.get('extraction')
    if not state or state['text'] != text:
        return
    cols = st.columns(len(state['runs']))
    for col, run in zip(cols, state['runs']):
        with col:
            st.subheader(run['model'])
            st.caption(f"{run['seconds']} sn")
            if run['parsed'] is not None:
                st.json(run['parsed'])
            else:
                st.code(run['raw'])
            if run['errors']:
                st.error('Şema hatası: ' + '; '.join(run['errors']))
            else:
                st.success('Şemaya uygun')
    best = state['runs'][0]
    if best['errors'] or not best['parsed']:
        return
    for warning in comparison_warnings(best['parsed'].get('expression'), state['source'].get('original_text')):
        st.warning(warning)
    needed = required_facts(best['parsed'].get('expression'))
    if not needed:
        st.info('Bu alıntıda kontrol edilebilir bir koşul yok (expression: null).')
        return
    st.subheader('Şirket bilgileri (bu şart için gerekenler)')
    facts = {}
    for i, fact in enumerate(needed):
        value = _fact_input(st, fact, i)
        if value is not None:
            facts[fact['key']] = {'value': value, **({'currency': fact['currency']} if fact.get('currency') else {})}
    result = assess_extracted(best['parsed'], facts, state['source'])
    st.metric('Ön değerlendirme', STATUS_TR.get(result['status'], result['status']))
    if result.get('preview_status'):
        st.caption('Model ifadesinin taslak hesabı: ' + preview_label(result['preview_status']) +
                   ' · Kaynak koşullarının tamamı doğrulanmadı.')
    st.caption(f"Geçici sonuç: {result['reason']}. Kaynak sayfası ve şartın anlamı insan tarafından doğrulanmalıdır.")
