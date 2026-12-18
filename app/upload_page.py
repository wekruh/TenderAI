"""Local, unreviewed PDF ingestion and index refresh."""
import os
from pathlib import Path

from app.search_cache import get_search
from core.ingestion.upload import ingest_upload

ROOT = Path(__file__).resolve().parents[1]


def render(st, db):
    st.caption('PDF dosyaları yerel olarak saklanır. İçerik ve kapsam insan tarafından doğrulanmış sayılmaz.')
    files = st.file_uploader('PDF belgeleri', type=['pdf'], accept_multiple_files=True)
    procedure = st.text_input('Prosedür kimliği (isteğe bağlı)').strip() or None
    lot = st.text_input('Lot (isteğe bağlı)').strip() or None
    version = st.text_input('Sürüm (isteğe bağlı)').strip() or None
    if st.button('Belgeleri işle ve indeksle', disabled=not files):
        directory = Path(os.environ.get('TENDERAI_UPLOAD_DIR', ROOT / 'data/processed/uploads'))
        for file in files:
            try:
                digest, pages, added = ingest_upload(db, file.getvalue(), file.name, directory,
                                                      procedure, lot, version)
                st.success(f'{file.name}: {pages} sayfa · {digest[:12]} · ' +
                           ('işlendi' if added else 'zaten mevcut'))
            except Exception as exc:
                st.error(f'{file.name} işlenemedi: {exc}')
        _index(st)
    if st.button('Arama indeksini yenile'):
        _index(st)


def _index(st):
    try:
        search = get_search()
        for strategy in ('fixed', 'section'):
            search.index(strategy)
        st.success('Arama indeksi güncellendi.')
    except Exception as exc:
        st.error(f'İndeks güncellenemedi. Belgeler yerel olarak korunuyor. {exc}')
