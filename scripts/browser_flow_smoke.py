"""Run a local Chrome flow against isolated data and cached models.

Set TENDERAI_TEST_DIR to a new empty directory, TENDERAI_CHROME to the
Chrome executable, and TENDERAI_EMBED_PATH to the local MiniLM snapshot.
Set TENDERAI_BASE_MODEL and TENDERAI_ADAPTER for the local V5 model.
"""
import json,os,sys,time,socket,subprocess,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
work=Path(os.environ['TENDERAI_TEST_DIR'])
if not work.is_dir() or any(work.iterdir()):
    raise ValueError('TENDERAI_TEST_DIR must be an existing empty directory')
env=dict(os.environ,TENDERAI_TEST_DB=str(work/'db.sqlite'),TENDERAI_UPLOAD_DIR=str(work/'uploads'))
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
url=f'http://127.0.0.1:{port}'
with (work/'server.log').open('w',encoding='utf8') as log:
    server=subprocess.Popen([sys.executable,'-m','streamlit','run',str(Path(__file__).with_name('browser_flow_wrapper.py')),'--server.headless','true','--server.address','127.0.0.1','--server.port',str(port),'--browser.gatherUsageStats','false'],env=env,stdout=log,stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(url+'/_stcore/health',timeout=1);break
            except OSError: time.sleep(1)
        else: raise RuntimeError('server startup timeout')
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['TENDERAI_CHROME'],headless=True)
            page=browser.new_page(viewport={'width':1500,'height':1000})
            page.set_default_timeout(60000)
            page.goto(url)
            def nav(name): page.get_by_text(name,exact=True).first.click()
            def field(label,value):
                x=page.get_by_label(label,exact=True);x.fill(value);x.press('Tab')
            def click(name): page.get_by_role('button',name=name,exact=True).click()
            def select(label,option):
                page.get_by_label(label,exact=True).click()
                page.get_by_text(option,exact=True).last.click()
            nav('Upload document')
            page.locator('input[type=file]').wait_for(state='attached')
            for filename,pid in [('EUSPA_OP_04_25.pdf','EUSPA/OP/04/25'),('BUDG_2026_OP_0013.pdf','BUDG/2026/OP/0013')]:
                field('Procedure ID (optional)',pid)
                page.locator('input[type=file]').set_input_files(str(next(root.rglob(filename))))
                click('Process and index documents')
                page.get_by_text('Search index updated.',exact=True).wait_for()
                print('uploaded',filename,flush=True)
            nav('Source search')
            select('Procedure','EUSPA/OP/04/25')
            field('Question','How many software development project references must a tenderer provide in EUSPA/OP/04/25, and under which conditions?')
            click('Search sources')
            page.get_by_text('Search results are source chunks that have not been human reviewed.',exact=True).wait_for()
            page.get_by_text('Generate an answer from these sources',exact=True).click()
            page.get_by_text('Generate an answer with local CUDA NF4',exact=True).click()
            click('Generate answer')
            page.get_by_text('Citations matching retrieved pages:',exact=False).first.wait_for()
            print('QA citation shown',flush=True)
            nav('Requirement extraction (fine-tuned)')
            page.wait_for_timeout(1800)
            page.get_by_label('Model settings').count()
            page.get_by_text('Model settings',exact=True).click()
            page.wait_for_timeout(1000)
            def select(label,option):
                page.get_by_label(label,exact=True).click()
                page.get_by_text(option,exact=True).last.click()
            device=page.get_by_role('combobox',name='Model device',exact=True)
            device.click()
            device.fill('CUDA')
            page.wait_for_timeout(600)
            print('device options',page.locator('[role=option]').all_inner_texts(),flush=True)
            page.locator('[role=option]').first.click()
            page.wait_for_timeout(1000)
            print('device value',device.input_value(),flush=True)
            print('device selected',flush=True)
            page.get_by_text('Two-stage + schema (F, experimental)',exact=True).click()
            page.get_by_text('CUDA NF4 (local 4-bit)',exact=True).click()
            page.get_by_text('Compare with base model',exact=True).click()
            field('Specification excerpt','The tenderer must have an annual turnover of at least EUR 500,000.')
            click('Extract requirement')
            page.get_by_text('Schema valid',exact=True).wait_for()
            print('F schema shown',flush=True)
            from scripts.import_draft_requirements import import_drafts
            counts,_=import_drafts(work/'db.sqlite')
            assert counts['inserted'] > 0, counts
            nav('Company and scenario')
            field('Company name','Synthetic browser company')
            field('Company facts JSON','{"turnover_average":{"value":500000,"currency":"EUR","window_years":2}}')
            click('Save company profile')
            page.get_by_text('Profile saved.',exact=True).wait_for()
            field('Hypothetical changes JSON','{"turnover_average":{"value":800000,"currency":"EUR","window_years":2}}')
            click('Save scenario')
            page.get_by_text('Scenario saved.',exact=True).wait_for()
            scenarios=page.get_by_role('combobox',name='Compare selected investments')
            scenarios.fill('Scenario 1')
            scenarios.press('Enter')
            page.wait_for_timeout(1000)
            click('Compare scenarios')
            page.get_by_text('Results — examined criteria',exact=True).wait_for()
            page.get_by_text('Combined scenario',exact=True).wait_for()
            print('company scenario growth shown',flush=True)
            assert page.locator('[data-testid=stException]').count()==0
            browser.close()
    finally:
        server.terminate()
        try:server.wait(timeout=10)
        except subprocess.TimeoutExpired:server.kill();server.wait()








