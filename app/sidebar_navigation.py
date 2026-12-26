"""Sidebar links for registered Streamlit pages."""


def render_sidebar(st, sections, *, show_additional=False):
    with st.sidebar:
        for title, pages in sections.items():
            if title == 'Additional tools' and not show_additional:
                continue
            st.markdown(f'**{title}**')
            for page in pages:
                st.page_link(page)
