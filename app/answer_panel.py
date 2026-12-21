"""Grounded answer from retrieved pages, on any platform (replaces the macOS-only MLX call)."""
from core.generation.answer import generate_answer
from core.models.local_model import DEFAULT_ADAPTER, DEFAULT_BASE

PROMPT_LABELS = {'advanced': 'Gelişmiş (JSON, atıf zorunlu, yetersiz kanıtı belirt)', 'advanced_v3': 'Koşul odaklı (deneysel)', 'baseline': 'Baseline (soru + kanıt)'}


def render_answer(st, question, hits, conn=None):
    if not st.checkbox('Bu kaynaklardan üretici yanıt oluştur'):
        return
    use_nf4 = st.checkbox('Yerel CUDA NF4 ile yanıt üret', value=False,
                          help='CUDA ve bitsandbytes gerekir. C+ temel modeli adaptörsüz kullanır.')
    combined = use_nf4 and st.checkbox('Deneysel birleşik kaynak yanıtı (C+)', value=False)
    prompt = ('advanced' if combined else
              st.radio('Prompt', list(PROMPT_LABELS), format_func=PROMPT_LABELS.get, horizontal=True))
    from core.generation.scoped_qa import named_comparison_procedures
    procedures = list(dict.fromkeys(h.get('procedure_id') for h in hits if h.get('procedure_id')))
    comparison = named_comparison_procedures(question, procedures)
    maximum = min(5, len(hits))
    minimum = min(len(comparison), maximum) if comparison else 1
    top = (maximum if combined else st.slider('Modele verilecek kaynak sayısı', minimum, maximum,
                     maximum if comparison else min(3, maximum))
           if maximum > minimum else maximum)
    if not st.button('Yanıt üret'):
        return
    from app.live_scoped_qa import live_answer, display_result
    scoped = live_answer(conn, question, hits) if conn is not None else None
    if scoped is not None:
        result = display_result(scoped, hits)
    else:
        result = None
    if result is None:
        result = _generate(st, question, hits, combined, use_nf4, prompt, top)
    if result is None:
        return
    _render_result(st, result, combined, prompt)


def _generate(st, question, hits, combined, use_nf4, prompt, top):
    try:
        from app.model_cache import get_model
        if combined:
            from app.grounded_qa import combined_base
        base = combined_base(DEFAULT_BASE) if combined else DEFAULT_BASE
        model = (get_model(base, None if combined else DEFAULT_ADAPTER or None, 'cuda', True)
                 if use_nf4 else get_model(DEFAULT_BASE, None))
    except ImportError:
        st.error('Model bağımlılıkları yok: pip install -r requirements-model.txt')
        return None
    except (OSError, ValueError, RuntimeError) as e:
        st.error(f'Model yüklenemedi: {e}')
        return None
    with st.spinner('Yanıt üretiliyor…'):
        if combined:
            from app.grounded_qa import generate_combined_answer
            result = generate_combined_answer(model, question, hits[:top])
        else:
            result = generate_answer(model, question, hits[:top], prompt)
    return result


def _render_result(st, result, combined, prompt):
    if result.get('unsupported'):
        st.error('Kaynaklarda doğrulanamadı. Model çıktısı yanıt olarak gösterilmiyor.')
    if result.get('insufficient'):
        st.info('Yetersiz kanıt')
    if not result.get('unsupported') and not result.get('insufficient'):
        st.subheader('Yanıt')
        if combined:
            st.caption('Deneysel C+ · ' + result.get('answer_mode', 'advanced'))
        st.write(result['answer'] or '(boş)')
        for excerpt in result.get('source_excerpts', []):
            st.caption(f"Kaynak bağlamı · {excerpt['document']} s.{excerpt['page']}")
            st.text(excerpt['text'])
    if result['uncertainty']:
        st.caption('Belirsizlik: ' + result['uncertainty'])
    if (prompt in ('advanced', 'advanced_v3') and not result.get('json_valid', False)
            and result.get('answer_mode') not in ('source_selection', 'experimental_quoted_generation', 'experimental_window_selection')):
        st.warning('Model istenen JSON biçiminde yanıt vermedi; yanıt gösterilmiyor.')
    ok = ', '.join(f'{d or "?"} s.{p}' for d, p in result['valid_citations'])
    bad = ', '.join(f'{d or "?"} s.{p}' for d, p in result['invalid_citations'])
    if ok:
        st.success('Getirilen sayfalarla eşleşen atıflar: ' + ok)
    if bad:
        st.error('Getirilen sayfalarda olmayan atıflar (uydurma olabilir): ' + bad)
    if not result['citations'] and not result['insufficient']:
        st.warning('Yanıtta atıf yok.')
    if not result.get('unsupported'):
        with st.expander('Ham model çıktısı'):
            st.code(result['raw'])
    st.warning('Model çıktısı otomatik olarak doğrulanmış değildir; kaynak sayfalarını kontrol edin. Uygunluk kararı değildir.')
