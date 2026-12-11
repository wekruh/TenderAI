"""Live TED API search inside the notices page."""
import datetime as dt

from core.api.ted import IT_CPV, TedError, default_window, search, store, summarize


def render_live_search(st, conn):
    with st.expander('Canlı TED araması (API)', expanded=False):
        st.caption('Avrupa Birliği resmi ihale günlüğü (TED) API\'sinden güncel ilanları çeker. İnternet bağlantısı gerekir.')
        codes = st.multiselect('CPV kodları', list(IT_CPV), default=['72000000', '48000000'], format_func=lambda c: f'{c} — {IT_CPV[c]}')
        start, end = default_window(30)
        c1, c2, c3 = st.columns(3)
        date_from = c1.date_input('Başlangıç', start, max_value=dt.date.today())
        date_to = c2.date_input('Bitiş', end, max_value=dt.date.today())
        limit = c3.number_input('En fazla ilan', 1, 100, 25)
        if st.button('TED\'de ara'):
            try:
                notices, total = search(codes, date_from, date_to, limit=int(limit))
                st.session_state['ted_live'] = (notices, total)
            except (TedError, ValueError) as e:
                st.error(str(e))
                st.session_state.pop('ted_live', None)
        live = st.session_state.get('ted_live')
        if not live:
            return
        notices, total = live
        st.write(f'{len(notices)} ilan gösteriliyor (toplam eşleşen: {total}).')
        st.dataframe([summarize(n) for n in notices], column_config={'link': st.column_config.LinkColumn('TED bağlantısı')})
        if notices and st.button('Bu ilanları veritabanına kaydet'):
            new, updated = store(conn, notices)
            st.success(f'{new} yeni ilan eklendi, {updated} ilan güncellendi.')
