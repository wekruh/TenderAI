"""Local, unreviewed PDF ingestion and index refresh."""
import os
from pathlib import Path

from app.search_cache import get_search
from core.ingestion.upload import ingest_upload

ROOT = Path(__file__).resolve().parents[1]


def render(st, db):
    st.caption('PDF files are stored locally. Their content and scope are not considered human verified.')
    files = st.file_uploader('PDF documents', type=['pdf'], accept_multiple_files=True)
    procedure = st.text_input('Procedure ID (optional)').strip() or None
    lot = st.text_input('Lot (optional)').strip() or None
    version = st.text_input('Version (optional)').strip() or None
    if st.button('Process and index documents', disabled=not files):
        directory = Path(os.environ.get('TENDERAI_UPLOAD_DIR', ROOT / 'data/processed/uploads'))
        for file in files:
            try:
                digest, pages, added = ingest_upload(db, file.getvalue(), file.name, directory,
                                                      procedure, lot, version)
                st.success(f'{file.name}: {pages} pages · {digest[:12]} · ' +
                           ('processed' if added else 'already exists'))
            except Exception as exc:
                st.error(f'{file.name} processing failed: {exc}')
        _index(st)
    if st.button('Refresh search index'):
        _index(st)


def _index(st):
    try:
        search = get_search()
        for strategy in ('fixed', 'section'):
            search.index(strategy)
        st.success('Search index updated.')
    except Exception as exc:
        st.error(f'Could not update the index. Documents remain stored locally. {exc}')
