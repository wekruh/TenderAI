"""Presentation of notice facts and their source metadata."""
from app.presentation_mode import show_details
from urllib.parse import urlparse

from app.flow_ui import review_label
from app.theme import table
from core.api.ted import first_text
from core.generation.answer import document_names


def _text(value):
    value = first_text(value)
    if isinstance(value, list):
        return ', '.join(map(str, value))
    return '' if value is None else str(value)


def _web_url(value):
    parsed = urlparse(value or '')
    return value if parsed.scheme in ('http', 'https') and parsed.netloc else None


def notice_facts(procedure, raw, notice):
    """Use sourced presentation metadata where available and retain live notice fields."""
    metadata = procedure.get('demo_metadata')
    if metadata:
        value = f"EUR {metadata['estimated_value_eur']:,}" if metadata.get('estimated_value_eur') is not None else ''
        return [('TED notice', metadata.get('notice_number')), ('Published', metadata.get('published')),
                ('Buyer', metadata.get('buyer')), ('Deadline', metadata.get('deadline')),
                ('Estimated value, excl. VAT', value), ('Buyer country', metadata.get('buyer_country'))]
    notice = notice or {}
    amount = _text(raw.get('estimated-value'))
    currency = _text(raw.get('currency'))
    return [('TED notice', raw.get('publication-number') or notice.get('id')),
            ('Published', raw.get('publication-date') or notice.get('published')),
            ('Buyer', raw.get('buyer-name')), ('Deadline', raw.get('deadline-date')),
            ('Estimated value, excl. VAT', ' '.join(x for x in (amount, currency) if x) if amount else ''),
            ('Buyer country', procedure.get('country') or raw.get('buyer-country'))]


def render_notice(st, procedure, raw, notice, documents, criteria_count):
    metadata = procedure.get('demo_metadata') or {}
    notice = notice or {}
    title = metadata.get('title') or procedure.get('title') or raw.get('notice-title') or raw.get('title')
    st.subheader(_text(title) or procedure['id'])
    st.caption('Procedure: ' + procedure['id'])
    facts = [(label, _text(value)) for label, value in notice_facts(procedure, raw, notice) if _text(value)]
    facts.extend([('Documents', str(len(documents))), ('Examined criteria', str(criteria_count))])
    table(st, ('Notice information', 'Value'), facts, widths=(30, 70))
    notice_url = _web_url(metadata.get('notice_url') or notice.get('source_url'))
    if notice_url:
        st.link_button('Open TED notice', notice_url)
    if documents:
        names = document_names()
        sources = metadata.get('document_sources') or {}
        st.markdown('**Linked documents**')
        st.dataframe([{'Document': names.get(d['id'], d['id'][:12]), 'Pages': d['pages'],
                       'Source': _web_url(sources.get(d['id']) or d['source_url'])} for d in documents],
                     width='stretch', hide_index=True,
                     column_config={'Source': st.column_config.LinkColumn('Source', display_text='Open')})
    else:
        st.info('No documents or criteria are linked to this procedure.')
    if show_details():
        with st.expander('Details · procedure and document references'):
            st.text('Procedure: ' + procedure['id'])
            st.text('Official reference: ' + (metadata.get('official_reference') or 'Unknown'))
            st.text('Notice type: ' + (_text(raw.get('form-type') or notice.get('form_type'))
                                      or ('Competition' if metadata else 'Unknown')))
            known = dict(facts)
            for label, _ in notice_facts(procedure, raw, notice):
                st.text(f'{label}: {known.get(label) or "Unknown"}')
            if metadata:
                st.text(metadata['deadline_note'])
                for label, key in (('TED XML', 'xml_url'), ('Deadline source', 'deadline_source')):
                    url = _web_url(metadata.get(key))
                    if url:
                        st.link_button(label, url)
            for doc in documents:
                st.text(f"{doc['id']} · Version: {doc['version'] or 'Unknown'} · Lot: {doc['lot_id'] or 'Unknown'}")
                st.text('Document status: ' + review_label(doc['verification_status']))
