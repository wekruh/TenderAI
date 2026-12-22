"""Live TED API search inside the notices page."""
import datetime as dt

from core.api.ted import IT_CPV, TedError, default_window, search, store, summarize


def render_live_search(st, conn):
    with st.expander('Live TED search (API)', expanded=False):
        st.caption('Fetches current notices from the European Union\'s official Tenders Electronic Daily (TED) API. An internet connection is required.')
        codes = st.multiselect('CPV codes', list(IT_CPV), default=['72000000', '48000000'], format_func=lambda c: f'{c} — {IT_CPV[c]}')
        start, end = default_window(30)
        c1, c2, c3 = st.columns(3)
        date_from = c1.date_input('Start date', start, max_value=dt.date.today())
        date_to = c2.date_input('End date', end, max_value=dt.date.today())
        limit = c3.number_input('Maximum notices', 1, 100, 25)
        if st.button('Search TED'):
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
        st.write(f'{len(notices)} notices shown (total matches: {total}).')
        st.dataframe([summarize(n) for n in notices], column_config={'link': st.column_config.LinkColumn('TED link')})
        if notices and st.button('Save these notices to the database'):
            new, updated = store(conn, notices)
            st.success(f'{new} new notices added, {updated} notices updated.')
