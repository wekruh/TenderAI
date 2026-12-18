"""Streamlit page: fine-tuned requirement extraction -> schema check -> facts -> deterministic assessment."""
import json
import pathlib

from app.flow_ui import preview_label
from core.extraction.model_extractor import DEFAULT_ADAPTER, DEFAULT_BASE, assess_extracted, required_facts, comparison_warnings
from core.models.local_model import V3_ADAPTER, V3_BASE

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


def _extractor(st, base, adapter, device=None, quantized=False):
    from app.model_cache import get_model
    from core.extraction.model_extractor import RequirementExtractor
    model = get_model(base, adapter, device, True) if quantized else get_model(base, adapter, device)
    return RequirementExtractor(model=model)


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
        preset = st.selectbox('Çıkarma modeli', ['Varsayılan / ortam', 'Colab V3', 'Özel adaptör', 'Yalnızca temel model'])
        base = st.text_input('Base model', V3_BASE if preset == 'Colab V3' else DEFAULT_BASE,
                             key=f'extraction_base_{preset}')
        device_choice = st.selectbox('Model aygıtı', ['Otomatik', 'CPU', 'MPS', 'CUDA'])
        device = {'Otomatik': None, 'CPU': 'cpu', 'MPS': 'mps', 'CUDA': 'cuda'}[device_choice]
        if device == 'mps':
            st.caption('MPS için Apple GPU desteği gerekir. Aygıt kullanılamazsa yükleme durur.')
        if preset == 'Colab V3':
            adapter = V3_ADAPTER
        elif preset == 'Özel adaptör':
            adapter = st.text_input('Adaptör klasörü', DEFAULT_ADAPTER, key='extraction_custom_adapter').strip()
        elif preset == 'Yalnızca temel model':
            adapter = None
        else:
            adapter = DEFAULT_ADAPTER or None
        if adapter:
            st.caption(f'Adaptör klasörü · {adapter}')
        elif preset == 'Yalnızca temel model' or preset == 'Varsayılan / ortam':
            st.caption('Yalnızca temel model kullanılacak.')
        compare = st.checkbox('Base model ile karşılaştır', value=True)
        use_f = st.checkbox('İki aşamalı + şema (F, deneysel)', value=False, disabled=not adapter,
                            help='V5 adaptörü ve xgrammar gerektirir. Çıktı insan onayı gerektirir.') and bool(adapter)
        nf4 = st.checkbox('CUDA NF4 (yerel 4-bit)', value=False, disabled=device != 'cuda',
                          help='CUDA, bitsandbytes ve yerel model dosyaları gerekir.') and device == 'cuda'
        missing = preset == 'Özel adaptör' and not adapter
        if adapter:
            folder = pathlib.Path(adapter).expanduser()
            missing = not ((folder / 'adapter_config.json').is_file() and any(
                (folder / name).is_file() for name in ('adapter_model.safetensors', 'adapter_model.bin')))
        if missing:
            st.error('Adaptör yapılandırması veya ağırlıkları bulunamadı. Bir adaptör klasörü seçin.')
    ex = examples()
    pick = st.selectbox('Örnek (gerçek şartname alıntıları)', ['— kendi metnim —'] + list(ex))
    source = {'document_id': 'user_input', 'page': 0}
    default = ''
    if pick in ex:
        default, meta = ex[pick]
        source = {'document_id': meta['document'], 'page': meta['page'],
                  'procedure_id': meta.get('procedure'), 'lot_id': meta.get('lot_id'),
                  'version': meta.get('version')}
    text = st.text_area('Şartname alıntısı', default, height=120)
    if text != default:
        source = {'document_id': 'user_input', 'page': 0}
    if st.button('Şartı çıkar', disabled=missing or (use_f and not adapter)) and text.strip():
        try:
            model = _extractor(st, base, adapter, device, nf4)
        except ImportError:
            st.error('Model bağımlılıkları yok: pip install -r requirements-model.txt')
            return
        except (OSError, ValueError, RuntimeError) as e:
            st.error(f'Model yüklenemedi: {e}')
            return
        try:
            if use_f:
                from core.extraction.f_method import extract_f
                runs = [extract_f(model.lm, text)]
            else:
                runs = [model.extract(text, use_adapter=bool(adapter))]
            if compare and adapter and model.has_adapter:
                runs.append(model.extract(text, use_adapter=False))
        except (RuntimeError, ValueError, ImportError, OSError) as e:
            st.error(f'Model çıkarımı tamamlanamadı: {e}')
            return
        st.session_state['extraction'] = {'text': text, 'runs': runs, 'model_settings': (base, adapter, device, use_f, compare, nf4),
                                          'source': {**source, 'original_text': text}}
    state = st.session_state.get('extraction')
    if not state or state['text'] != text or state.get('model_settings') != (base, adapter, device, use_f, compare, nf4):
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
