"""Offline checks for the Windows teammate demo setup (no downloads, no GPU, no Streamlit).

These tests read the repository text only, so they run on Linux as well. The PowerShell
parser check and the -CheckOnly run were done manually on the reference PC.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / 'scripts' / 'setup_demo.ps1'
START = ROOT / 'scripts' / 'start_demo.ps1'
HELPER = ROOT / 'scripts' / 'setup_demo_models.py'
SUMS = ROOT / 'scripts' / 'demo_assets.sha256'
GROUNDED = ROOT / 'app' / 'grounded_qa.py'
REQ_FILES = [ROOT / 'requirements-demo' / name for name in ('model.txt', 'app.txt', 'retrieval.txt')]

BASE = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'
EMBED = '1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
CROSS = '233902d25c440f23af6f7d6e94d2946bac0bee0a'

# Folder fragments that start_demo.ps1 uses (relative to %LOCALAPPDATA%). Each must
# appear in start_demo.ps1 and in setup_demo.ps1, so the two stay in step.
FOLDER_FRAGMENTS = [
    'TenderAI-v5\\venv',
    'TenderAI-app-check311\\Lib\\site-packages',
    'TenderAI-retrieval-deps',
    'TenderAI-v8\\sharded\\',
    'TenderAI-v5\\full-retry\\adapter',
    'TenderAI-retrieval-models',
    'models--sentence-transformers--all-MiniLM-L6-v2',
    'models--cross-encoder--ms-marco-MiniLM-L-6-v2',
    'TenderAI-final-rehearsal\\demo-state-9docs',
]
# start_demo.ps1 also names this folder, but the launcher copies it from the rehearsal
# copy at first start, so the setup does not create it.
NOT_CREATED_BY_SETUP = {'TenderAI-live-demo-state'}


def _read(path):
    return path.read_text(encoding='utf-8')


class DemoSetupTests(unittest.TestCase):
    def test_every_folder_start_demo_expects_is_created_by_setup(self):
        start = _read(START)
        setup = _read(SETUP)
        for fragment in FOLDER_FRAGMENTS:
            with self.subTest(folder=fragment):
                self.assertIn(fragment, start, 'start_demo.ps1 no longer uses this folder')
                self.assertIn(fragment, setup, 'setup_demo.ps1 does not create this folder')
        for name in NOT_CREATED_BY_SETUP:
            self.assertIn(name, start)

    def test_revisions_agree_between_scripts_and_app(self):
        setup = _read(SETUP)
        helper = _read(HELPER)
        start = _read(START)
        grounded = _read(GROUNDED)
        self.assertIn(BASE, start)
        self.assertIn(BASE, setup)
        self.assertIn(BASE, grounded)
        self.assertIn(BASE, helper)
        self.assertIn(EMBED, start)
        self.assertIn(EMBED, setup)
        self.assertIn(EMBED, helper)
        self.assertIn(CROSS, setup)
        self.assertIn(CROSS, helper)
        # No other 40-character revision may appear in the setup or helper.
        pattern = re.compile(r'(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])')
        allowed = {BASE, EMBED, CROSS}
        for text, label in ((setup, 'setup_demo.ps1'), (helper, 'setup_demo_models.py')):
            self.assertEqual(set(pattern.findall(text)) - allowed, set(), label)

    def test_requirement_files_are_fully_pinned(self):
        pin = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*==[A-Za-z0-9.+_-]+$')
        for path in REQ_FILES:
            with self.subTest(file=path.name):
                pins = [line.strip() for line in _read(path).splitlines()
                        if line.strip() and not line.lstrip().startswith('#')]
                self.assertGreater(len(pins), 0)
                for line in pins:
                    self.assertRegex(line, pin)

    def test_torch_is_pinned_to_the_cu128_build(self):
        model = _read(REQ_FILES[0])
        self.assertIn('torch==2.7.1+cu128', model)
        self.assertIn('https://download.pytorch.org/whl/cu128', _read(SETUP))

    def test_setup_script_is_ascii(self):
        data = SETUP.read_bytes()
        self.assertEqual([i for i, b in enumerate(data) if b > 127], [])

    def test_start_script_is_ascii_apart_from_its_byte_order_mark(self):
        data = START.read_bytes()
        if data.startswith(b'\xef\xbb\xbf'):
            data = data[3:]
        self.assertEqual([i for i, b in enumerate(data) if b > 127], [])

    def test_assets_checksum_file_format(self):
        text = SUMS.read_text(encoding='ascii')
        self.assertRegex(text, r'^[0-9a-f]{64}  TenderAI-demo-assets\.zip\n$')

    def test_launchers_call_the_scripts(self):
        setup_bat = _read(ROOT / 'START_DEMO_SETUP.bat')
        start_bat = _read(ROOT / 'START_DEMO.bat')
        self.assertIn('scripts\\setup_demo.ps1', setup_bat)
        self.assertIn('-ExecutionPolicy Bypass', setup_bat)
        self.assertIn('scripts\\start_demo.ps1', start_bat)
        self.assertIn('http://127.0.0.1:8501', start_bat)
        tools_bat = _read(ROOT / 'START_DEMO_TOOLS.bat')
        self.assertIn('scripts\\start_demo.ps1', tools_bat)
        self.assertIn('-AdditionalTools %*', tools_bat)
        self.assertNotIn('-AdditionalTools', start_bat)
        start_script = _read(START)
        self.assertIn('[switch]$AdditionalTools', start_script)
        self.assertIn("TENDERAI_ADDITIONAL_TOOLS = $(if ($AdditionalTools) { '1' } else { '0' })", start_script)
        self.assertIn('SetEnvironmentVariable($key, $previous[$key]', start_script)
        for name in ('START_DEMO_SETUP.bat', 'START_DEMO.bat', 'START_DEMO_TOOLS.bat'):
            self.assertTrue((ROOT / name).read_bytes().isascii(), name)


    def test_rerun_does_not_download_qwen_again_after_reshard(self):
        # Step 7 deletes the Qwen download folder, so step 6 must not require it once the resharded model exists.
        setup = _read(SETUP)
        step6 = setup[setup.index("Start-Step 'Public embedding"):setup.index('# 7. Reshard')]
        step7 = setup[setup.index('# 7. Reshard'):setup.index('# 8. Assets')]
        self.assertIn("Join-Path $v8Out 'reshard_manifest.json'", step6)
        self.assertLess(step6.index("'reshard_manifest.json'"), step6.index('Invoke-QwenDownload'))
        self.assertIn('Invoke-QwenDownload', step7)
        self.assertIn("Test-Stamp 'reshard-started' $v8Out", step7)

    def test_antivirus_guidance_does_not_suggest_an_exclusion(self):
        guide = _read(ROOT / 'docs' / 'TEAMMATE_SETUP.md')
        row = [line for line in guide.splitlines() if line.startswith('| Antivirus')]
        self.assertEqual(len(row), 1)
        self.assertNotIn('exception', row[0].lower())
        self.assertIn('Do not turn antivirus protection off', row[0])

    def test_bat_files_use_crlf_line_endings(self):
        self.assertIn('*.bat text eol=crlf', _read(ROOT / '.gitattributes'))


if __name__ == '__main__':
    unittest.main()
