"""Run a local, isolated Streamlit presentation rehearsal with Playwright.

Install playwright and a Chromium browser separately. The original SQLite
and Chroma data are copied to a temporary directory before starting the app.
"""
import argparse
import json
import os
import pathlib
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=pathlib.Path, default=ROOT / 'data/processed')
    parser.add_argument('--extract-only', action='store_true', help='Test only real adapter extraction')
    parser.add_argument('--models', action='store_true', help='Also run real generation and adapter extraction')
    parser.add_argument('--output', type=pathlib.Path, help='Write a JSON summary')
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright

    results = {}
    with tempfile.TemporaryDirectory(prefix='tenderai-rehearsal-') as temp:
        isolated = pathlib.Path(temp)
        processed = isolated / 'data/processed'
        processed.mkdir(parents=True)
        src = args.data_dir.resolve() / 'tenderai.sqlite'
        if not src.is_file():
            raise FileNotFoundError('Run local bootstrap before the rehearsal')
        with sqlite3.connect(src.as_uri() + '?mode=ro', uri=True) as original:
            with sqlite3.connect(processed / 'tenderai.sqlite') as copy:
                original.backup(copy)
        shutil.copytree(args.data_dir / 'chroma', processed / 'chroma')
        wrapper = isolated / 'wrapper.py'
        wrapper.write_text(f"""import sys, runpy
from pathlib import Path
root = Path({str(ROOT)!r})
isolated = Path({str(isolated)!r})
sys.path.insert(0, str(root))
import database.store as store
initialize = store.initialize
connect = store.connect
db = isolated / 'data/processed/tenderai.sqlite'
store.initialize = lambda: initialize(db)
import core.retrieval.search as search
search.ROOT = isolated
search.connect = lambda: connect(db)
runpy.run_path(str(root / 'app/main.py'), run_name='__main__')
""")
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        env = dict(os.environ, PYTHONPATH=str(ROOT), HF_HUB_OFFLINE='1',
                   TOKENIZERS_PARALLELISM='false', OMP_NUM_THREADS='4')
        with (isolated / 'server.log').open('w+') as log:
            server = subprocess.Popen([sys.executable, '-m', 'streamlit', 'run', str(wrapper),
                                       '--server.headless', 'true', '--server.address', '127.0.0.1',
                                       '--server.port', str(port), '--browser.gatherUsageStats', 'false'],
                                      cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                url = f'http://127.0.0.1:{port}'
                for _ in range(120):
                    if server.poll() is not None:
                        raise RuntimeError('Streamlit exited during startup')
                    try:
                        urllib.request.urlopen(url + '/_stcore/health', timeout=1).close()
                        break
                    except OSError:
                        time.sleep(0.5)
                else:
                    raise TimeoutError('Streamlit did not start')
                with sync_playwright() as pw:
                    chrome = os.environ.get('TENDERAI_CHROME')
                    mac_chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
                    if not chrome and pathlib.Path(mac_chrome).is_file():
                        chrome = mac_chrome
                    browser = pw.chromium.launch(headless=True, **({'executable_path': chrome} if chrome else {}))
                    try:
                        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
                        page.set_default_timeout(60000)
                        errors = []
                        page.on('pageerror', lambda exc: errors.append(str(exc)))

                        def settle():
                            page.wait_for_timeout(1500)
                            assert page.locator('[data-testid="stException"]').count() == 0

                        def fill(label, value):
                            field = page.get_by_label(label, exact=True).filter(visible=True)
                            field.fill(str(value))
                            field.press('Tab')
                            settle()

                        def tab(label):
                            page.get_by_role('tab', name=label, exact=True).click()
                            settle()

                        def extract_model():
                            page.get_by_text('Requirement extraction (fine-tuned)', exact=True).click()
                            excerpt = page.get_by_label('Specification excerpt')
                            excerpt.fill('Average yearly turnover of the last two financial years above EUR 650,000.')
                            excerpt.press('Tab')
                            settle()
                            page.get_by_text('Model settings', exact=True).click()
                            settle()
                            compare = page.get_by_label('Compare with base model')
                            if compare.is_checked():
                                page.get_by_text('Compare with base model', exact=True).click()
                                settle()
                            assert not compare.is_checked()
                            page.get_by_role('button', name='Extract requirement').click()
                            page.get_by_text('fine-tuned', exact=True).first.wait_for(timeout=420000)
                            settle()
                            column = page.locator('[data-testid="stColumn"]').filter(
                                has=page.get_by_text('fine-tuned', exact=True)).first
                            detail = column.inner_text()
                            results['adapter_comparison_warning'] = 'Not all source conditions have been verified.' in page.locator('body').inner_text()
                            results['adapter_extraction'] = 'schema_error' if 'Schema error:' in detail else 'schema_passed'
                            if 'Schema error:' in detail:
                                results['adapter_schema_detail'] = detail[-1000:]
                            print('Adapter:', results['adapter_extraction'], flush=True)
                            assert results['adapter_extraction'] == 'schema_passed', results.get('adapter_schema_detail')

                        if args.extract_only:
                            page.goto(url, wait_until='networkidle')
                            extract_model()
                        else:
                            page.goto(url, wait_until='networkidle')
                            page.get_by_text('Company profile', exact=True).wait_for()
                            fill('Company name', 'Presentation synthetic company')
                            fill('Average annual turnover (last 2 years)', 500000)
                            fill('Latest-year turnover', 600000)
                            page.get_by_role('button', name='Save profile', exact=True).click()
                            settle()
                            tab('2. Notice')
                            fill('Search notices', 'no-such-procedure-xyz')
                            assert page.get_by_text('No procedures match this filter.').is_visible()
                            fill('Search notices', 'EUROHPC/2026/OP/0004')
                            tab('3. Requirements')
                            assert page.get_by_text('\u26aa Unknown', exact=False).first.is_visible()
                            page.locator('summary').filter(has_text='Average yearly turnover').first.click()
                            settle()
                            assert page.get_by_text('Technical correction proposal · awaiting human review',
                                                    exact=True).filter(visible=True).first.is_visible()
                            results['profile_notice_requirements'] = 'passed'
                            print('Profile, notice and requirements passed', flush=True)
                            tab('4. Scenario')
                            fill('Scenario name', 'Turnover rehearsal')
                            fill('Average annual turnover (last 2 years)', 800000)
                            page.get_by_role('button', name='Save scenario').click()
                            settle()
                            selector = page.get_by_role('combobox', name='Scenarios to compare')
                            selector.focus()
                            selector.press('ArrowDown')
                            settle()
                            selector.press('Enter')
                            settle()
                            selector.press('Escape')
                            settle()
                            page.get_by_role('button', name='Compare scenarios').click()
                            settle()
                            assert 'Newly satisfied criteria: 0' in page.locator('body').inner_text()
                            results['scenario_unknown_safe'] = 'passed'
                            print('Scenario passed', flush=True)
                            tab('5. Question')
                            page.get_by_role('button', name='Search sources').click()
                            settle()
                            assert page.get_by_text('Enter a question.').is_visible()
                            for label, question in [
                                ('turnover', 'What is the minimum annual turnover required?'),
                                ('unanswerable', 'Which company won the EUROHPC/2026/OP/0004 contract?')]:
                                fill('Your question', question)
                                page.get_by_role('button', name='Search sources').click()
                                page.get_by_text('sources found', exact=False).first.wait_for(timeout=240000)
                                settle()
                                results[label + '_retrieval'] = 'passed'
                                print(label + ' retrieval passed', flush=True)
                                if args.models:
                                    check = page.get_by_label('Generate an answer from these sources')
                                    if not check.is_checked():
                                        check.focus()
                                        check.press('Space')
                                        settle()
                                    page.get_by_role('button', name='Generate answer').click()
                                    page.get_by_text('Could not verify this in the sources', exact=False).or_(
                                        page.get_by_text('Insufficient evidence:', exact=False)).or_(
                                        page.get_by_role('heading', name='Answer', exact=True)).first.wait_for(timeout=420000)
                                    settle()
                                    body = page.locator('body').inner_text()
                                    start = body.rfind('Answer\n')
                                    results[label + '_answer'] = (body[start:start+500] if start >= 0 else
                                        'unsupported' if 'Could not verify this in the sources' in body else 'insufficient')
                                    if label == 'unanswerable':
                                        assert results[label + '_answer'] in ('unsupported', 'insufficient'), 'Review the displayed answer'
                            fill('Your question', 'Different question after search')
                            assert not page.get_by_role('button', name='Generate answer').is_visible()
                            assert not page.get_by_text('sources found', exact=False).first.is_visible()
                            results['stale_search_cleared'] = 'passed'
                            if args.models:
                                extract_model()
                        results['browser_errors'] = errors
                        assert not errors, errors
                    finally:
                        browser.close()
            except Exception:
                log.flush()
                log.seek(0)
                print(log.read()[-4000:], file=sys.stderr)
                raise
            finally:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if args.output:
        args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
