"""Generate the clean V5 Colab notebook."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
nb = json.loads((ROOT / 'finetune/colab_extraction_v4.ipynb').read_text())

def set_source(i, source):
    nb['cells'][i]['source'] = source.strip().splitlines(keepends=True)

set_source(0, """
# TenderAI V5 English extraction

Academic noncommercial experiment using Qwen2.5-3B-Instruct under the Qwen Research License. Use a free GPU runtime. Upload the verified V5 ZIP when prompted. The notebook uses the unchanged public synthetic V4 splits, runs smoke and 64-example pilot stages, then trains for two epochs after finite-loss and artifact checks. The held-out synthetic evaluation compares the same quantized base and adapter. No real documents are uploaded. Only the compact final adapter, metrics and evidence are downloaded. Runtime checkpoints are excluded.
""")
s = ''.join(nb['cells'][1]['source'])
s = s[s.index('assert ZIP_PATH.is_file()'):]
s = s.replace('tenderai-v4', 'tenderai-v5')
set_source(1, """
from pathlib import Path
import hashlib, json, os, stat, sys, tempfile, zipfile
from google.colab import files
uploaded = files.upload()
assert set(uploaded) == {'tenderai-v5-colab.zip'}, 'Upload only the V5 project ZIP'
ZIP_PATH = Path('/content/tenderai-v5-colab.zip')
print('Archive SHA256:', hashlib.sha256(ZIP_PATH.read_bytes()).hexdigest())
MODEL_ID = 'Qwen/Qwen2.5-3B-Instruct'
MODEL_REVISION = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'
""" + s)
set_source(2, """## Install and verify GPU
The notebook uses the Colab CUDA PyTorch installation and pinned application dependencies.""")
s = ''.join(nb['cells'][4]['source']).replace("data/finetune/v4", "data/finetune/v4")
set_source(4, s)
s = ''.join(nb['cells'][6]['source']).replace("'*.model']", "'*.model', 'LICENSE']")
set_source(6, s)
set_source(5, """## Download the pinned public base
Base weights remain in the runtime cache and are excluded from the export.""")
set_source(7, """## Training and evaluation
Each stage starts from the pinned base. Stage gates verify finite losses and saved adapters. Full training selects the lowest validation loss checkpoint.""")
set_source(8, """
import uuid, subprocess
RUN_DIR = Path('/content') / ('tenderai-v5-run-' + uuid.uuid4().hex[:10])
RUN_DIR.mkdir()
env = os.environ.copy()
env.update(PYTHONPATH=str(ROOT), PYTHONUNBUFFERED='1', WANDB_DISABLED='true')
def run_logged(command, log_name):
    print('Running:', ' '.join(map(str, command)), flush=True)
    with (RUN_DIR / log_name).open('w', encoding='utf-8') as log:
        process = subprocess.Popen(list(map(str, command)), cwd=ROOT, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in process.stdout:
            print(line, end='', flush=True)
            log.write(line)
            log.flush()
        code = process.wait()
    if code:
        raise RuntimeError(f'Command failed with exit code {code}. See {RUN_DIR / log_name}')
def train_command(stage):
    cmd = [sys.executable, '-m', 'finetune.train_v5', '--model-path', str(MODEL_PATH),
           '--data', str(DATA), '--output', str(RUN_DIR / stage), '--stage', stage]
    if stage == 'pilot':
        cmd += ['--smoke-output', str(RUN_DIR / 'smoke')]
    if stage == 'full':
        cmd += ['--smoke-output', str(RUN_DIR / 'smoke'), '--pilot-output', str(RUN_DIR / 'pilot')]
    return cmd
def portable_config(adapter):
    path = adapter / 'adapter_config.json'
    config = json.loads(path.read_text(encoding='utf-8'))
    config['base_model_name_or_path'] = MODEL_ID
    config['revision'] = MODEL_REVISION
    path.write_text(json.dumps(config, indent=2) + '\\n', encoding='utf-8')
def eval_command(stage, split, limit=None):
    cmd = [sys.executable, '-m', 'finetune.colab_evaluate_v4', '--model', str(MODEL_PATH),
           '--adapter', str(RUN_DIR / stage / 'adapter'), '--data', str(DATA),
           '--split', split, '--out', str(RUN_DIR / (stage + '_evaluation'))]
    if limit is not None:
        cmd += ['--limit', str(limit)]
    return cmd
run_metadata = {'model': MODEL_ID, 'revision': MODEL_REVISION, 'gpu': gpu.name,
                'versions': versions, 'data_sha256': {
                    s: hashlib.sha256((DATA / f'{s}.jsonl').read_bytes()).hexdigest() for s in splits}}
(RUN_DIR / 'environment.json').write_text(json.dumps(run_metadata, indent=2), encoding='utf-8')
print('Output directory:', RUN_DIR)
""")
set_source(9, """
run_logged(train_command('smoke'), 'smoke_training.log')
""")
set_source(10, """## Pilot and full training
The training program checks the previous stage's artifacts and finite losses before starting the next stage.""")
set_source(11, """
run_logged(train_command('pilot'), 'pilot_training.log')
run_logged(train_command('full'), 'full_training.log')
portable_config(RUN_DIR / 'full/adapter')
""")
set_source(12, """
run_logged(eval_command('full', 'test_synthetic'), 'full_evaluation.log')
print((RUN_DIR / 'full_evaluation/comparison.md').read_text(encoding='utf-8'))
""")
set_source(13, """## Export compact evidence
Only the final adapter, training specifications, stage summaries, synthetic evaluation and environment metadata are exported. Checkpoints and base weights are excluded.""")
set_source(14, """
import shutil
export = RUN_DIR / 'export'
export.mkdir()
for name in ('environment.json',):
    shutil.copy2(RUN_DIR / name, export / name)
for stage in ('smoke', 'pilot', 'full'):
    dest = export / stage
    dest.mkdir()
    for name in ('training_spec.json', 'run_info.json', 'training_log.json'):
        shutil.copy2(RUN_DIR / stage / name, dest / name)
adapter = RUN_DIR / 'full/adapter'
for name in ('adapter_config.json', 'adapter_model.safetensors', 'LICENSE', 'NOTICE'):
    assert (adapter / name).is_file()
(export / 'full/adapter').mkdir()
for name in ('adapter_config.json', 'adapter_model.safetensors', 'LICENSE', 'NOTICE'):
    shutil.copy2(adapter / name, export / 'full/adapter' / name)
shutil.copytree(RUN_DIR / 'full_evaluation', export / 'full_evaluation')
manifest = {str(p.relative_to(export)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in export.rglob('*') if p.is_file()}
(export / 'SHA256SUMS.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
archive_path = Path(shutil.make_archive(str(RUN_DIR / 'tenderai-v5-results'), 'zip', root_dir=export))
print('Results ZIP:', archive_path, 'bytes:', archive_path.stat().st_size,
      'SHA256:', hashlib.sha256(archive_path.read_bytes()).hexdigest())
files.download(str(archive_path))
""")
for cell in nb['cells']:
    if cell['cell_type'] == 'code':
        cell['outputs'] = []
        cell['execution_count'] = None
(ROOT / 'finetune/colab_extraction_v5.ipynb').write_text(json.dumps(nb, indent=1, ensure_ascii=False) + '\n')
