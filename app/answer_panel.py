"""Grounded answer from retrieved pages, on any platform (replaces the macOS-only MLX call)."""
from app.presentation_mode import show_details
import os

from core.generation.answer import generate_answer
from core.models.local_model import DEFAULT_ADAPTER, DEFAULT_BASE

INSUFFICIENT_EVIDENCE = 'Insufficient evidence: no answer could be verified in the retrieved pages.'

PROMPT_LABELS = {'advanced': 'Advanced (JSON, citations required, flag insufficient evidence)', 'advanced_v3': 'Condition-focused (experimental)', 'baseline': 'Baseline (question + evidence)'}


def render_answer(st, question, hits, conn=None):
    if not st.checkbox('Generate an answer from these sources'):
        return
    from app.model_cache import demo_nf4
    with st.expander('Answer settings'):
        use_nf4 = st.checkbox('Generate an answer with local CUDA NF4', value=demo_nf4(),
                              help='Requires CUDA and bitsandbytes. C+ uses the base model without an adapter.')
        scoped_only = os.environ.get('TENDERAI_SCOPED_ONLY') == '1'
        direct = False if scoped_only else st.checkbox('Use the generative model directly', value=demo_nf4())
        short = not scoped_only and st.checkbox('Generate short answer', value=demo_nf4())
        combined = use_nf4 and st.checkbox('Experimental combined source answer (C+)', value=False)
        prompt = ('advanced' if combined else
                  st.radio('Prompt', list(PROMPT_LABELS), format_func=PROMPT_LABELS.get, horizontal=True))
        from core.generation.scoped_qa import named_comparison_procedures
        procedures = list(dict.fromkeys(h.get('procedure_id') for h in hits if h.get('procedure_id')))
        comparison = named_comparison_procedures(question, procedures)
        maximum = min(5, len(hits))
        minimum = min(len(comparison), maximum) if comparison else 1
        top = (maximum if combined else st.slider('Number of sources to provide to the model', minimum, maximum,
                         maximum if comparison else min(3, maximum))
               if maximum > minimum else maximum)
    if not st.button('Generate answer', type='primary'):
        return
    from app.live_scoped_qa import live_answer, display_result
    scoped = None if direct else (live_answer(conn, question, hits) if conn is not None else None)
    if scoped is not None:
        from core.generation.answer import document_names
        names = document_names()
        result = display_result(scoped, [dict(h, document_name=h.get('document_name') or names.get(h['document_id'])) for h in hits])
    else:
        result = None
    generator_used = direct or scoped is None
    if result is None:
        generator_used = True
        result = _generate(st, question, hits, combined, use_nf4, prompt, top, short)
    if result is None:
        return
    if not combined:
        st.caption(_answer_source_label(generator=generator_used))
    _render_result(st, result, combined, prompt)


def _answer_source_label(generator):
    if not generator:
        return 'Answer source: rule-based inference (generative model not used)'
    from pathlib import Path
    import json
    base = DEFAULT_BASE
    path = Path(base).expanduser()
    label = path.name if path.is_absolute() else base
    if path.is_dir() and len(path.name) == 40 and all(ch in '0123456789abcdefABCDEF' for ch in path.name):
        try:
            config = json.loads((path / 'config.json').read_text(encoding='utf-8'))
            tokenizer = json.loads((path / 'tokenizer_config.json').read_text(encoding='utf-8'))
            if (config.get('model_type') == 'qwen2' and config.get('hidden_size') == 2048
                    and config.get('num_hidden_layers') == 36 and tokenizer.get('chat_template')):
                label = 'Qwen2.5-3B-Instruct'
            else:
                label = path.name
        except (OSError, ValueError, TypeError):
            label = path.name
    return f'Answer source: generative model ({label}, adapter disabled)'


def _generate(st, question, hits, combined, use_nf4, prompt, top, short=False):
    try:
        from app.model_cache import demo_nf4, get_answer_model, get_model
        if combined:
            from app.grounded_qa import combined_base
        base = combined_base(DEFAULT_BASE) if combined else DEFAULT_BASE
        if combined:
            model = (get_model(base, None, 'cuda', True) if use_nf4
                     else get_model(DEFAULT_BASE, None))
        elif use_nf4 and not demo_nf4():
            model = get_model(DEFAULT_BASE, DEFAULT_ADAPTER or None, 'cuda', True)
        elif not use_nf4 and demo_nf4():
            model = get_model(DEFAULT_BASE, None)
        else:
            model = get_answer_model()
    except ImportError:
        st.error('Model dependencies are missing: pip install -r requirements-model.txt')
        return None
    except (OSError, ValueError, RuntimeError) as e:
        st.error(f'Model loading failed: {e}')
        return None
    with st.spinner('Generating answer…'):
        if combined:
            from app.grounded_qa import generate_combined_answer
            result = generate_combined_answer(model, question, hits[:top])
        else:
            result = generate_answer(model, question, hits[:top], prompt)
        if short:
            from core.generation.short_answer import generate_short_answer
            result = dict(result, short_answer=generate_short_answer(model, question, result))
    return result


def render_excerpt(st, excerpt):
    from html import escape
    st.caption(f"{excerpt['document']}, p. {excerpt['page']}")
    st.html('<blockquote style="border-left:3px solid #005A70;padding-left:1rem;margin:0;white-space:pre-wrap">'
            + escape(excerpt['text']) + '</blockquote>')


def review_passage(question, hits, names):
    """Only display a candidate literally present on a retrieved page, never as a checked answer."""
    from core.generation.answer import selection_passages
    for excerpt in selection_passages(question, hits, names, limit=1):
        for hit in hits:
            if (names.get(hit['document_id']) == excerpt['document'] and hit['page'] == excerpt['page']
                    and excerpt['text'] in ' '.join((hit.get('context') or hit.get('text') or '').split())):
                return excerpt
    return None


def render_supported_answer(st, result, combined):
    st.subheader('Answer')
    if combined:
        st.caption('Experimental C+ · ' + result.get('answer_mode', 'advanced'))
    short = result.get('short_answer')
    if short:
        st.caption('Short answer (generative model)')
        st.text(short)
    elif short == '':
        st.caption('The short answer could not be verified against the source and was not shown.')
    excerpts = result.get('source_excerpts', [])
    if result.get('answer_mode') == 'source_selection':
        st.caption('Source quotation')
    if not any(e['text'] == result['answer'] for e in excerpts):
        st.write(result['answer'] or '(empty)')
    if not excerpts:
        for document, page in result.get('valid_citations', []):
            st.caption(f"{document}, p. {page}")
    for excerpt in excerpts:
        render_excerpt(st, excerpt)


def _render_result(st, result, combined, prompt):
    if result.get('unsupported'):
        st.error('Could not verify this in the sources. The model output is not shown as an answer.')
    if result.get('insufficient'):
        st.info(INSUFFICIENT_EVIDENCE)
    if not result.get('unsupported') and not result.get('insufficient'):
        render_supported_answer(st, result, combined)
    if result['uncertainty']:
        st.caption('Uncertainty: ' + result['uncertainty'])
    if (prompt in ('advanced', 'advanced_v3') and not result.get('json_valid', False)
            and result.get('answer_mode') not in ('source_selection', 'experimental_quoted_generation', 'experimental_window_selection')):
        st.warning('The model did not respond in the requested JSON format; the answer is not shown.')
    ok = ', '.join(f'{d or "?"} p.{p}' for d, p in result['valid_citations'])
    bad = ', '.join(f'{d or "?"} p.{p}' for d, p in result['invalid_citations'])
    if ok:
        st.caption('Citations matching retrieved pages: ' + ok)
    if bad:
        st.error('Citations not found on retrieved pages (may be fabricated): ' + bad)
    if not result['citations'] and not result['insufficient']:
        st.warning('The answer contains no citations.')
    if not result.get('unsupported'):
        if show_details():
            with st.expander('Details · raw model output'):
                st.code(result['raw'])
    st.warning('The model output is not automatically verified. Check the source pages. This is not an eligibility decision.')
