"""Local, unreviewed PDF ingestion and index refresh."""
from app.presentation_mode import show_details
import os
from pathlib import Path

from app.search_cache import get_search
from core.ingestion.upload import ingest_upload

ROOT = Path(__file__).resolve().parents[1]


def render(st, db):
    files = st.file_uploader('PDF documents', type=['pdf'], accept_multiple_files=True)
    scope, lots, versions = st.columns([2, 1, 1])
    procedure = scope.text_input('Procedure ID (optional)').strip() or None
    lot = lots.text_input('Lot (optional)').strip() or None
    version = versions.text_input('Version (optional)').strip() or None
    process, refresh = st.columns(2)
    if process.button('Process and index documents', type='primary', disabled=not files):
        directory = Path(os.environ.get('TENDERAI_UPLOAD_DIR', ROOT / 'data/processed/uploads'))
        for file in files:
            try:
                digest, pages, added = ingest_upload(db, file.getvalue(), file.name, directory,
                                                      procedure, lot, version)
                st.success(f'{file.name}: {pages} pages · ' +
                           ('processed' if added else 'already exists'))
                if show_details():
                    with st.expander('Details · document ID'):
                        st.text(digest)
            except Exception as exc:
                st.error(f'{file.name} processing failed: {exc}')
        _index(st)
    if refresh.button('Refresh search index'):
        _index(st)


def _index(st):
    try:
        search = get_search()
        for strategy in ('fixed', 'section'):
            search.index(strategy)
        st.success('Search index updated.')
    except Exception as exc:
        st.error(f'Could not update the index. Documents remain stored locally. {exc}')
