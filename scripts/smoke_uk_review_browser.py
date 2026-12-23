"""Headless synthetic UK review flow. Requires Playwright and a local Chrome."""
import argparse
import hashlib
import json
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright
from scripts.local_review_ui import make_server
from scripts.uk_review_ui import LICENSE, UkReviewStore, load_uk_candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chrome', type=Path, required=True)
    args = parser.parse_args()
    if not args.chrome.is_file():
        parser.error('Local Chrome executable required')
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        text = 'Bidders must demonstrate a current ratio of 1.2 or more.'
        ocid = 'ocds-h6vhtk-123abc'
        ident = hashlib.sha256((ocid + '\n' + text).encode()).hexdigest()
        source = dict(ocid=ocid, release_id='fixture', release_date='2024-01-01',
                      json_pointer='/tender/selectionCriteria/criteria/0/description',
                      archive_url='https://data.open-contracting.org/en/publication/41/download?name=2024.jsonl.gz',
                      archive_registry='https://data.open-contracting.org/en/publication/41', archive_line=1,
                      compiled_record_sha256='a'*64, license=LICENSE,
                      record_url='https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?ocid=' + ocid)
        manifest = path / 'source.jsonl'
        second_ocid = 'ocds-h6vhtk-456def'
        second_text = 'Bidders must be registered in the trade register.'
        second_id = hashlib.sha256((second_ocid + '\n' + second_text).encode()).hexdigest()
        second_source = {**source, 'ocid': second_ocid,
                         'record_url': 'https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?ocid=' + second_ocid}
        manifest.write_text('\n'.join(json.dumps(row) for row in (
            dict(id=ident, text=text, source=source), dict(id=second_id, text=second_text, source=second_source))), encoding='utf8')
        rows = load_uk_candidates(manifest)
        rows[ident]['candidate'] = {'disposition': 'partial', 'targets': [{'evidence': text, 'target': {
            'type': 'financial_ratio', 'scope': 'company', 'mandatory': 'mandatory',
            'expression': {'op': 'ge', 'field': 'current_ratio', 'value': 1.2}}}]}
        store = UkReviewStore(path / 'test.sqlite', rows)
        with make_server(rows, store, check=lambda _: None) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(executable_path=str(args.chrome), headless=True)
                    page = browser.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(f'http://127.0.0.1:{server.server_port}')
                    if 'en az 1.2' not in page.locator('body').inner_text():
                        raise RuntimeError('Model interpretation missing')
                    page.get_by_role('button', name='Evet doğru').click()
                    page.get_by_text('Düzenle', exact=True).click()
                    page.get_by_label('Doğru yorum nasıl olmalı?').fill('Sentetik düzeltme')
                    page.get_by_role('button', name='Düzeltmeyi kaydet ve ilerle').click()
                    page.get_by_text('Tüm örneklere geri bildirim verildi.').wait_for()
                    if errors or len(store.feedback()) != 2 or store.reviewed_fingerprints():
                        raise RuntimeError(f'Browser review failed: {errors}')
                    browser.close()
            finally:
                server.shutdown()
                thread.join()
    print('Sentetik Türkçe inceleme akışı geçti')


if __name__ == '__main__':
    main()
