"""Shared presentation helpers for the projector friendly interface."""
from html import escape


def page_header(st, title, lead):
    st.title(title)
    if lead:
        st.markdown(f'<p class="tenderai-lead">{lead}</p>', unsafe_allow_html=True)


def table(st, headers, rows, *, highlight=(), alert=(), widths=()):
    """Wrap every cell. Escape all text, including excerpts from public documents."""
    def row_html(row, tag):
        cells = []
        for value in row:
            content = escape(str(value)).replace("\n", "<br>")
            if tag == "td" and value in highlight:
                content = f'<strong class="tenderai-accent">{content}</strong>'
            elif tag == "td" and value in alert:
                content = f'<strong class="tenderai-alert">{content}</strong>'
            cells.append(f"<{tag}>{content}</{tag}>")
        return "<tr>" + "".join(cells) + "</tr>"

    columns = "".join(f'<col style="width:{width}%">' for width in widths)
    st.html(f'<table class="tenderai-table"><colgroup>{columns}</colgroup>'
            f'<thead>{row_html(headers, "th")}</thead><tbody>'
            + "".join(row_html(row, "td") for row in rows) + "</tbody></table>")


def details(st, label):
    return st.expander(label, expanded=False)


def finding(st, compared, result, choice):
    st.markdown('<hr class="tenderai-rule">', unsafe_allow_html=True)
    columns = st.columns(3, gap="large")
    for column, label, body in zip(
        columns,
        ("What we compared", "What happened", "What we chose and why"),
        (compared, result, choice),
    ):
        with column:
            st.markdown(f'<div class="tenderai-finding-label">{label}</div>', unsafe_allow_html=True)
            st.write(body)


def apply_styles(st):
    """Small structural CSS only; colors and typography come from native theme tokens."""
    st.markdown(
        """<style>
        [data-testid="stMainBlockContainer"] { padding-top: 3.75rem !important; padding-bottom: 2rem; }
        [data-testid="stMain"] h1 { padding: 0 0 .35rem; }
        [data-testid="stMain"] h2 { padding: .45rem 0 .15rem; }
        [data-testid="stMain"] h3 { padding: .4rem 0 .65rem; }
        [data-testid="stCaptionContainer"] { color: #526575; opacity: 1; }
        [data-testid="stVerticalBlock"] { gap: 10px !important; }
        [data-testid="stMarkdownContainer"]:has(.tenderai-rule) { margin: 0; padding: 0; }
        [data-testid="stMarkdownContainer"] p.tenderai-lead {
            color: #1B2B36; font-size: 1.08rem; margin: -.25rem 0 6px;
        }
        .tenderai-muted { color: #526575; font-size: .92rem; margin-top: 0; }
        .tenderai-group-title { color: #1B2B36; font-size: 1.12rem; font-weight: 650; margin: .1rem 0 0; }
        [data-testid="stMarkdownContainer"] hr.tenderai-rule {
            border: 0; border-top: 1px solid #CBD5DC; margin: 4px 0 !important;
        }
        .tenderai-finding-label { color: #526575; font-size: .86rem; font-weight: 700; margin-bottom: .35rem; }
        table.tenderai-table { width: 100%; color: #1B2B36; border-collapse: collapse; font-size: .94rem; }
        table.tenderai-table :is(th, td) {
            text-align: left; border: 0; border-bottom: 1px solid #D9E1E5;
            padding: .45rem .65rem; line-height: 1.38; vertical-align: top; overflow-wrap: anywhere;
        }
        table.tenderai-table :is(th, td):first-child { padding-left: 0; }
        table.tenderai-table th { font-size: .87rem; color: #526575; font-weight: 650; }
        .tenderai-accent { color: #005A70; }
        .tenderai-alert { color: #B3403A; }
        </style>""",
        unsafe_allow_html=True,
    )
