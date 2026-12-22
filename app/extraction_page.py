"""Streamlit page: fine-tuned requirement extraction -> schema check -> facts -> deterministic assessment."""
import json
import pathlib

from app.flow_ui import preview_label
from core.extraction.model_extractor import DEFAULT_ADAPTER, DEFAULT_BASE, assess_extracted, required_facts, comparison_warnings
from core.models.local_model import V3_ADAPTER, V3_BASE

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATUS_LABELS = {'satisfied': 'Satisfied', 'not_satisfied': 'Not satisfied', 'unknown': 'Unknown (insufficient evidence)', 'not_applicable': 'Not applicable'}


def examples():
    path = ROOT / 'data/finetune/test_real.jsonl'
    out = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            meta = row['metadata']
            text = row['messages'][1]['content'].split('\n', 1)[-1]
            out[f"{meta['id']} — {meta['document']} p.{meta['page']}"] = (text, meta)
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
        choice = st.selectbox(label, ['Unknown', 'Yes', 'No'], key=f'fact{idx}')
        return None if choice == 'Unknown' else choice == 'Yes'
    raw = st.text_input(label + (' — separate with commas' if kind == 'list' else ''), key=f'fact{idx}',
                        placeholder='Leave blank for Unknown')
    if not raw.strip():
        return None
    if kind == 'list':
        return [x.strip() for x in raw.split(',') if x.strip()]
    if kind == 'number':
        try:
            return float(raw.replace(',', '.')) if '.' in raw or ',' in raw else int(raw)
        except ValueError:
            st.error(f'{label}: enter a number')
            return None
    return raw.strip()


def render(st):
    from app.model_cache import demo_nf4
    demo_mode = demo_nf4()
    st.caption('The model only suggests structure. The output is checked against a schema; the deterministic decision engine evaluates it using the company facts you enter. Missing information remains "Unknown." The result is not human approved.')
    with st.expander('Model settings'):
        preset = st.selectbox('Extraction model', ['Default / environment', 'Colab V3', 'Custom adapter', 'Base model only'])
        base = st.text_input('Base model', V3_BASE if preset == 'Colab V3' else DEFAULT_BASE,
                             key=f'extraction_base_{preset}')
        device_options = ['CUDA', 'Automatic', 'CPU', 'MPS'] if demo_mode else ['Automatic', 'CPU', 'MPS', 'CUDA']
        device_choice = st.selectbox('Model device', device_options)
        device = {'Automatic': None, 'CPU': 'cpu', 'MPS': 'mps', 'CUDA': 'cuda'}[device_choice]
        if device == 'mps':
            st.caption('MPS requires Apple GPU support. Loading stops if the device is unavailable.')
        if preset == 'Colab V3':
            adapter = V3_ADAPTER
        elif preset == 'Custom adapter':
            adapter = st.text_input('Adapter folder', DEFAULT_ADAPTER, key='extraction_custom_adapter').strip()
        elif preset == 'Base model only':
            adapter = None
        else:
            adapter = DEFAULT_ADAPTER or None
        if adapter:
            st.caption(f'Adapter folder · {adapter}')
        elif preset == 'Base model only' or preset == 'Default / environment':
            st.caption('The base model only will be used.')
        compare = st.checkbox('Compare with base model', value=True)
        use_f = st.checkbox('Two-stage + schema (F, experimental)', value=demo_mode, disabled=not adapter,
                            help='Requires the V5 adapter and xgrammar. The output requires human approval.') and bool(adapter)
        nf4 = st.checkbox('CUDA NF4 (local 4-bit)', value=demo_mode, disabled=device != 'cuda',
                          help='Requires CUDA, bitsandbytes, and local model files.') and device == 'cuda'
        missing = preset == 'Custom adapter' and not adapter
        if adapter:
            folder = pathlib.Path(adapter).expanduser()
            missing = not ((folder / 'adapter_config.json').is_file() and any(
                (folder / name).is_file() for name in ('adapter_model.safetensors', 'adapter_model.bin')))
        if missing:
            st.error('Adapter configuration or weights were not found. Select an adapter folder.')
    ex = examples()
    pick = st.selectbox('Example (real specification excerpts)', ['— enter my own text —'] + list(ex))
    source = {'document_id': 'user_input', 'page': 0}
    default = ''
    if pick in ex:
        default, meta = ex[pick]
        source = {'document_id': meta['document'], 'page': meta['page'],
                  'procedure_id': meta.get('procedure'), 'lot_id': meta.get('lot_id'),
                  'version': meta.get('version')}
    text = st.text_area('Specification excerpt', default, height=120)
    if text != default:
        source = {'document_id': 'user_input', 'page': 0}
    if st.button('Extract requirement', disabled=missing or (use_f and not adapter)) and text.strip():
        try:
            model = _extractor(st, base, adapter, device, nf4)
        except ImportError:
            st.error('Model dependencies are missing: pip install -r requirements-model.txt')
            return
        except (OSError, ValueError, RuntimeError) as e:
            st.error(f'Model loading failed: {e}')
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
            st.error(f'Model extraction failed: {e}')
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
            st.caption(f"{run['seconds']} seconds")
            if run['parsed'] is not None:
                st.json(run['parsed'])
            else:
                st.code(run['raw'])
            if run['errors']:
                st.error('Schema error: ' + '; '.join(run['errors']))
            else:
                st.success('Schema valid')
    best = state['runs'][0]
    if best['errors'] or not best['parsed']:
        return
    for warning in comparison_warnings(best['parsed'].get('expression'), state['source'].get('original_text')):
        st.warning(warning)
    needed = required_facts(best['parsed'].get('expression'))
    if not needed:
        st.info('This excerpt contains no checkable condition (expression: null).')
        return
    st.subheader('Company facts (required for this criterion)')
    facts = {}
    for i, fact in enumerate(needed):
        value = _fact_input(st, fact, i)
        if value is not None:
            facts[fact['key']] = {'value': value, **({'currency': fact['currency']} if fact.get('currency') else {})}
    result = assess_extracted(best['parsed'], facts, state['source'])
    st.metric('Preliminary assessment', STATUS_LABELS.get(result['status'], result['status']))
    if result.get('preview_status'):
        st.caption('Draft preview of the model expression: ' + preview_label(result['preview_status']) +
                   ' · Not all source conditions have been verified.')
    st.caption(f"Provisional result: {result['reason']}. The source page and meaning of the criterion must be verified by a human.")
