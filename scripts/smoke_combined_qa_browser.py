"""Exercise C+ and retained A in installed Chrome against an isolated index copy.

Run under monitor_gpu_job.py. Requires a prepared local base, embedding snapshot,
Chrome, Playwright and an existing indexed state. No private files are committed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('state', 'questions', 'work', 'chrome'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if args.work.exists() or not args.chrome.is_file():
        parser.error('Work directory must be new and Chrome must exist')
    root = Path(__file__).resolve().parents[1]
    questions = json.loads(args.questions.read_text(encoding='utf8'))
    names = {q['sha256']: q['document'] for q in questions}
    by_id = {q['id']: q for q in questions}
    args.work.mkdir(parents=True)
    shutil.copytree(args.state, args.work / 'state')
    names_path = args.work / 'names.json'
    names_path.write_text(json.dumps(names), encoding='utf8')
    env = dict(os.environ, TENDERAI_TEST_DB=str(args.work / 'state/db.sqlite'),
               TENDERAI_UI_NAMES=str(names_path), TENDERAI_UPLOAD_DIR=str(args.work / 'uploads'))
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    with (args.work / 'server.log').open('w', encoding='utf8') as log:
        server = subprocess.Popen([sys.executable, '-m', 'streamlit', 'run',
            str(root / 'scripts/combined_qa_ui_wrapper.py'), '--server.headless', 'true',
            '--server.address', '127.0.0.1', '--server.port', str(port),
            '--browser.gatherUsageStats', 'false'], env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(120):
                try:
                    urllib.request.urlopen(url + '/_stcore/health', timeout=1).close()
                    break
                except OSError:
                    if server.poll() is not None:
                        raise RuntimeError('Streamlit exited during startup')
                    time.sleep(1)
            else:
                raise RuntimeError('Streamlit startup timeout')
            results = []
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=str(args.chrome), headless=True)
                try:
                    for ident, expected, phrase, expected_page in [
                            ('unseen-16', 'experimental_window_selection', 'No profit is allowed on sub-contractors work share.', 's.61'),
                            ('unseen-02', 'source_selection', 'overtime work', 's.12')]:
                        q = by_id[ident]
                        page = browser.new_page(viewport={'width': 1500, 'height': 1000})
                        page.set_default_timeout(180000)
                        start = time.monotonic()
                        page.goto(url)
                        page.get_by_text('Source search', exact=True).click()
                        page.get_by_label('Procedure', exact=True).click()
                        page.get_by_text(q['procedure'], exact=True).last.click()
                        field = page.get_by_label('Question', exact=True)
                        field.fill(q['question'])
                        field.press('Tab')
                        page.get_by_role('button', name='Search sources', exact=True).click()
                        page.get_by_text('Search results are not an eligibility decision.', exact=True).wait_for()
                        for label in ('Generate an answer from these sources',
                                      'Generate an answer with local CUDA NF4',
                                      'Experimental combined source answer (C+)', 'Generate answer'):
                            page.get_by_text(label, exact=True).click()
                        page.get_by_text('Experimental C+ · ' + expected, exact=True).wait_for()
                        citation = page.get_by_text('Citations matching retrieved pages:', exact=False).first
                        citation.wait_for()
                        context = page.get_by_text('Source context ·', exact=False).first
                        context.wait_for()
                        answer = page.locator('[data-testid=stMarkdownContainer] p').filter(has_text=phrase).first
                        answer.wait_for()
                        source = page.locator('[data-testid=stText]').filter(has_text=phrase).first
                        source.wait_for()
                        assert expected_page in citation.inner_text()
                        assert page.locator('[data-testid=stException]').count() == 0
                        results.append({'id': ident, 'mode': expected,
                            'answer': answer.inner_text(), 'source': source.inner_text(),
                            'citation': citation.inner_text(), 'context': context.inner_text(),
                            'seconds': round(time.monotonic() - start, 1)})
                        page.close()
                finally:
                    browser.close()
            (args.work / 'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf8')
            print(json.dumps(results, ensure_ascii=False), flush=True)
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == '__main__':
    main()
