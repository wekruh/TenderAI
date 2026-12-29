"""Streamlit page: fine-tuned requirement extraction -> schema check -> facts -> deterministic assessment."""
from app.presentation_mode import show_details
import json
import os
import pathlib

from app.flow_ui import FIELD_LABELS, describe_expression, marked_status, preview_label
from app.theme import table
from core.extraction.model_extractor import DEFAULT_ADAPTER, DEFAULT_BASE, assess_extracted, required_facts, comparison_warnings
from core.models.local_model import V3_ADAPTER, V3_BASE

ROOT = pathlib.Path(__file__).resolve().parents[1]

def render_runs(st, runs):
    titles = {'base': 'Base model', 'base (no adapter found)': 'Base model (no adapter found)',
              'fine-tuned': 'Fine-tuned', 'F · experimental': 'Fine-tuned (two-step)'}
    ordered = sorted(runs, key=lambda run: not run['model'].startswith('base'))
    valid = []
    for col, run in zip(st.columns(len(ordered)), ordered):
        with col:
            title = titles.get(run['model'], run['model'])
            st.subheader(title)
            parsed = run['parsed']
            if isinstance(parsed, dict) and not run['errors']:
                fields = [('Condition', describe_expression(parsed.get('expression')))]
                for key, label in [('type', 'Type'), ('scope', 'Scope'), ('mandatory', 'Obligation')]:
                    if key in parsed:
                        fields.append((label, str(parsed[key]).replace('_', ' ')))
                table(st, ('Field', 'Value'), fields, widths=(30, 70))
            if run['errors']:
                st.error('Schema error: ' + '; '.join(run['errors']))
            else:
                valid.append(title)
            if show_details():
                with st.expander('Details · raw JSON'):
                    if run.get('seconds') is not None:
                        st.caption(f"{run['model']} · {run['seconds']} seconds")
                    st.code(run['raw'], language='json')
                    if parsed is not None:
                        st.json(parsed)
    if valid:
        st.caption('Format valid: ' + ' · '.join(valid))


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


def _fact_label(fact):
    """Display qualifiers in the fact key without changing the key used for assessment."""
    field, _, qualifiers = fact['key'].partition('[')
    label = FIELD_LABELS.get(field, field.replace('_', ' '))
    parts = [label[:1].upper() + label[1:]]
    if qualifiers:
        for item in qualifiers.removesuffix(']').split(','):
            name, _, value = item.partition('=')
            if name == 'window_years':
                parts.append(f"{value} {'year' if value == '1' else 'years'}")
            else:
                parts.append(f"{name.replace('_', ' ')}: {value.replace('_', ' ')}")
    return ', '.join(parts) + (f" ({fact['currency']})" if fact.get('currency') else '')


def _fact_input(st, fact, idx):
    label = _fact_label(fact)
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
    ex = examples()
    def example_name(name):
        if name not in ex:
            return name
        excerpt, meta = ex[name]
        preview = ' '.join(excerpt.split())
        if len(preview) > 68:
            preview = preview[:65] + '…'
        return f"{meta['document']}, p. {meta['page']} · {preview}"

    pick = st.selectbox('Example (real specification excerpts)', ['— enter my own text —'] + list(ex),
                        format_func=example_name)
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
    if pick in ex and text == default:
        if show_details():
            with st.expander('Details · excerpt source'):
                st.caption(pick)
    with st.expander('Model settings'):
        preset = st.selectbox('Extraction model', ['Default / environment', 'Colab V3', 'Custom adapter', 'Base model only'])
        base = V3_BASE if preset == 'Colab V3' else DEFAULT_BASE
        if show_details():
            with st.expander('Details · model and adapter paths'):
                base = st.text_input('Base model', base, key=f'extraction_base_{preset}')
        device_options = ['CUDA', 'Automatic', 'CPU', 'MPS'] if demo_mode else ['Automatic', 'CPU', 'MPS', 'CUDA']
        device_choice = st.selectbox('Model device', device_options)
        device = {'Automatic': None, 'CPU': 'cpu', 'MPS': 'mps', 'CUDA': 'cuda'}[device_choice]
        if device == 'mps':
            st.caption('MPS requires Apple GPU support. Loading stops if the device is unavailable.')
        if preset == 'Colab V3':
            adapter = V3_ADAPTER
        elif preset == 'Custom adapter':
            with (st.expander('Details · custom adapter path') if show_details() else st.container()):
                adapter = st.text_input('Adapter folder', DEFAULT_ADAPTER, key='extraction_custom_adapter').strip()
        elif preset == 'Base model only':
            adapter = None
        else:
            adapter = DEFAULT_ADAPTER or None
        if adapter:
            if show_details():
                with st.expander('Details · selected adapter'):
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
    if st.button('Extract requirement', type='primary', disabled=missing or (use_f and not adapter)) and text.strip():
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
    render_runs(st, state['runs'])
    best = state['runs'][0]
    if best['errors'] or not best['parsed']:
        return
    for warning in comparison_warnings(best['parsed'].get('expression'), state['source'].get('original_text')):
        st.warning(warning)
    needed = required_facts(best['parsed'].get('expression'))
    if not needed:
        st.info('This excerpt contains no checkable condition (expression: null).')
        return
    if os.environ.get('TENDERAI_DEMO_STATE') and not show_details():
        return
    st.subheader('Company facts (required for this criterion)')
    facts = {}
    for i, fact in enumerate(needed):
        value = _fact_input(st, fact, i)
        if value is not None:
            facts[fact['key']] = {'value': value, **({'currency': fact['currency']} if fact.get('currency') else {})}
    result = assess_extracted(best['parsed'], facts, state['source'])
    qualification = ' (insufficient evidence)' if result['status'] == 'unknown' else ''
    st.html('<strong>Preliminary assessment</strong> · ' + marked_status(result['status']) + qualification)
    if result.get('preview_status'):
        st.caption('Draft preview of the model expression: ' + preview_label(result['preview_status']) +
                   ' · Not all source conditions have been verified.')
    st.caption(f"Provisional result: {result['reason']}. The source page and meaning of the criterion must be verified by a human.")
