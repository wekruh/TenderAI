"""Live TED API search inside the notices page."""
from app.presentation_mode import show_details
import datetime as dt
import json

from app.theme import table

from core.api.ted import IT_CPV, TedError, default_window, search, store, summarize


def _procedure(title):
    # TED prefixes the source title with country and subject in the requested language.
    return ' – '.join(str(title or 'Unknown').split(' – ')[:2])


def render_saved_notices(st, conn):
    filters, pages = st.columns([3, 1])
    form = filters.selectbox('Notice type', ['all', 'competition', 'result'], format_func=str.capitalize)
    rows = conn.execute('select id,published,form_type,procedure_id,raw_json from notices '
                        + ('where form_type=?' if form != 'all' else '') + ' limit 100',
                        () if form == 'all' else (form,)).fetchall()
    size = 10
    page = pages.number_input('Page', 1, max(1, (len(rows) + size - 1) // size), 1)
    visible = rows[(page - 1) * size:page * size]
    labels = {'cont-modif': 'Contract change'}
    display = []
    for row in visible:
        try:
            raw = json.loads(row['raw_json'] or '{}')
        except (TypeError, ValueError):
            raw = {}
        title = raw.get('notice-title') if isinstance(raw, dict) else None
        if isinstance(title, dict):
            title = title.get('eng')
        kind = row['form_type'] or 'Unknown'
        display.append((row['id'], (row['published'] or 'Unknown')[:10],
                        labels.get(kind, kind.capitalize()), _procedure(title)))
    table(st, ('Notice', 'Published', 'Type', 'Procedure'), display, widths=(17, 17, 19, 47))
    if show_details():
        with st.expander('Details · procedure IDs and publication dates'):
            st.dataframe([{'Notice': r['id'], 'Published': r['published'], 'Type': r['form_type'],
                           'Procedure': r['procedure_id']} for r in rows], hide_index=True, width='stretch')


def render_live_search(st, conn):
    with st.expander('Live TED search (API)', expanded=False):
        st.caption('Fetches current notices from the European Union\'s official Tenders Electronic Daily (TED) API. An internet connection is required.')
        codes = st.multiselect('CPV codes', list(IT_CPV), default=['72000000', '48000000'], format_func=lambda c: f'{c} — {IT_CPV[c]}')
        start, end = default_window(30)
        c1, c2, c3 = st.columns(3)
        date_from = c1.date_input('Start date', start, max_value=dt.date.today())
        date_to = c2.date_input('End date', end, max_value=dt.date.today())
        limit = c3.number_input('Maximum notices', 1, 100, 25)
        if st.button('Search TED', type='primary'):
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
        summaries = [summarize(n) for n in notices]
        st.dataframe([dict(row, procedure=_procedure(row['title'])) for row in summaries],
                     hide_index=True, width='stretch',
                     column_order=['publication_number', 'date', 'form_type', 'procedure', 'link'],
                     column_config={'publication_number': 'Notice', 'date': 'Published',
                                    'form_type': 'Type', 'procedure': 'Procedure',
                                    'link': st.column_config.LinkColumn('TED link', display_text='Open')})
        if show_details():
            with st.expander('Details · titles, buyers and CPV codes'):
                st.dataframe([{'Notice': row['publication_number'], 'Title': row['title'],
                               'Buyer': row['buyer'], 'CPV': row['cpv'], 'Procedure ID': row['procedure_id']} for row in summaries],
                             width='stretch', hide_index=True)
        if notices and st.button('Save these notices to the database', type='primary'):
            new, updated = store(conn, notices)
            st.success(f'{new} new notices added, {updated} notices updated.')
