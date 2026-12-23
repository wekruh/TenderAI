"""Build the team demo assets zip (adapter + demo state) outside the repository.

Run on the machine that holds the verified local demo files:
    python scripts/build_demo_assets.py
Defaults: adapter from %LOCALAPPDATA%\\TenderAI-v5\\full-retry\\adapter, demo state from
%LOCALAPPDATA%\\TenderAI-final-rehearsal\\demo-state-9docs, output to
%USERPROFILE%\\TenderAI-demo-assets\\TenderAI-demo-assets.zip. The checksum file is
written to scripts/demo_assets.sha256 in the repository.

What it does:
- copies the adapter and demo state (SQLite databases through the backup API, then
  integrity_check and journal_mode=DELETE, so no -wal or -shm files are left);
- replaces the local base-model path in adapter_config.json and README.md with the
  public model id Qwen/Qwen2.5-3B-Instruct (the adapter's revision is null, so the loader
  does not read that value; LICENSE and NOTICE are kept unchanged);
- writes manifest.json (SHA-256 and size per file) and README.txt;
- writes a deterministic zip (fixed timestamps, sorted entries) and re-reads it to verify;
- scans every file, including the databases, for the Windows user-folder marker and the
  current user name, and reports the hits.
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile

REPO = pathlib.Path(__file__).resolve().parents[1]
BASE_ID = 'Qwen/Qwen2.5-3B-Instruct'
BASE_REVISION = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'
ZIP_NAME = 'TenderAI-demo-assets.zip'
# A local snapshot path of the base model, written with either slash style and escaped or not.
LOCAL_BASE_PATH = re.compile(
    r'[A-Za-z]:(?:\\+)Users(?:\\+)[^\\"\s]+(?:\\+)\.cache(?:\\+)huggingface(?:\\+)hub'
    r'(?:\\+)models--Qwen--Qwen2\.5-3B-Instruct(?:\\+)snapshots(?:\\+)' + BASE_REVISION)
ZIP_TIME = (1980, 1, 1, 0, 0, 0)
TEXT_SUFFIXES = {'.json', '.md', '.txt', '.yml', '.yaml', '.cfg', '.py', '.jinja', '.model', '.csv', '.jsonl'}
DB_SUFFIXES = {'.sqlite', '.sqlite3', '.db'}

README_TEXT = """TenderAI demo assets (version 1)

Contents
- adapter/   LoRA adapter for Qwen/Qwen2.5-3B-Instruct (research use). LICENSE and NOTICE are included.
- state/     Demo database, retrieval index and notices for the nine-document demo.
- manifest.json  SHA-256 and size of every file above.

Use
Run scripts/setup_demo.ps1 from the TenderAI repository (or START_DEMO_SETUP.bat). It checks
this zip against scripts/demo_assets.sha256, unpacks it and compares every file with manifest.json.

Licence
The base model Qwen/Qwen2.5-3B-Instruct is distributed under the Qwen RESEARCH LICENSE AGREEMENT
(non-commercial). Keep the LICENSE and NOTICE files with the adapter. Do not publish this zip.
"""


def read_text_exact(path):
    with open(path, encoding='utf-8', newline='') as f:
        return f.read()


def write_text_exact(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def copy_sqlite(src, dst):
    """Consistent copy of a SQLite file, including any pending WAL content."""
    source = sqlite3.connect(str(src))
    try:
        target = sqlite3.connect(str(dst))
        try:
            source.backup(target)
            target.execute('PRAGMA journal_mode=DELETE')
            result = target.execute('PRAGMA integrity_check').fetchone()[0]
            if result != 'ok':
                raise RuntimeError(f'integrity_check failed for copy of {src.name}: {result}')
        finally:
            target.close()
    finally:
        source.close()
    for suffix in ('-wal', '-shm', '-journal'):
        leftover = pathlib.Path(str(dst) + suffix)
        if leftover.exists():
            leftover.unlink()


def copy_tree(src_root, dst_root, report):
    for src in sorted(p for p in src_root.rglob('*') if p.is_file()):
        rel = src.relative_to(src_root)
        dst = dst_root / rel
        if src.name.endswith(('-wal', '-shm', '-journal')):
            report.append(('skipped (SQLite side file, content is in the database copy)', str(rel)))
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() in DB_SUFFIXES:
            copy_sqlite(src, dst)
            report.append(('database', str(rel)))
        elif src.name == 'adapter_config.json':
            config = json.loads(read_text_exact(src))
            if config.get('revision') is not None:
                raise RuntimeError('Adapter revision is set; the base path check would apply. Review before building.')
            config['base_model_name_or_path'] = BASE_ID
            write_text_exact(dst, json.dumps(config, indent=2, ensure_ascii=False) + '\n')
            report.append(('edited', str(rel)))
        elif src.suffix.lower() in TEXT_SUFFIXES and LOCAL_BASE_PATH.search(read_text_exact(src)):
            text = read_text_exact(src)
            new_text, count = LOCAL_BASE_PATH.subn(BASE_ID, text)
            write_text_exact(dst, new_text)
            report.append(('edited', f'{rel} ({count} base-path replacement(s))'))
        else:
            shutil.copyfile(src, dst)
            report.append(('copied', str(rel)))


def scan_for_personal_paths(root, markers):
    hits = {}
    for path in sorted(p for p in root.rglob('*') if p.is_file()):
        data = path.read_bytes()
        for marker in markers:
            count = data.count(marker)
            if count:
                hits.setdefault(str(path.relative_to(root)).replace('\\', '/'), []).append((marker.decode('ascii'), count))
    return hits


def build(args):
    local = pathlib.Path(os.environ.get('LOCALAPPDATA', ''))
    adapter_src = pathlib.Path(args.adapter) if args.adapter else local / 'TenderAI-v5' / 'full-retry' / 'adapter'
    state_src = pathlib.Path(args.state) if args.state else local / 'TenderAI-final-rehearsal' / 'demo-state-9docs'
    out_dir = pathlib.Path(args.out) if args.out else pathlib.Path(os.environ.get('USERPROFILE', '~')) / 'TenderAI-demo-assets'
    for needed in ('adapter_config.json', 'adapter_model.safetensors', 'LICENSE', 'NOTICE'):
        if not (adapter_src / needed).is_file():
            raise SystemExit(f'Missing adapter file: {adapter_src / needed}')
    if not (state_src / 'data' / 'processed' / 'tenderai.sqlite').is_file():
        raise SystemExit(f'Missing demo database under: {state_src}')
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / ZIP_NAME
    if zip_path.exists() and not args.force:
        raise SystemExit(f'{zip_path} exists; rebuild with --force')

    staging = pathlib.Path(tempfile.mkdtemp(prefix='tenderai-assets-'))
    try:
        report = []
        stage = staging / 'stage'
        copy_tree(adapter_src, stage / 'adapter', report)
        # The demo state is the data/ tree of the demo state folder (notices.json is inside it).
        copy_tree(state_src / 'data', stage / 'state' / 'data', report)
        files = sorted(p for p in stage.rglob('*') if p.is_file())
        manifest_files = []
        for path in files:
            rel = path.relative_to(stage).as_posix()
            manifest_files.append({'path': rel, 'size': path.stat().st_size, 'sha256': sha256_file(path)})
        manifest = {'name': 'TenderAI demo assets', 'version': 1, 'base_model': BASE_ID,
                    'base_revision': BASE_REVISION, 'files': manifest_files}
        write_text_exact(stage / 'manifest.json', json.dumps(manifest, indent=2, sort_keys=True) + '\n')
        write_text_exact(stage / 'README.txt', README_TEXT)

        members = sorted(p for p in stage.rglob('*') if p.is_file())
        with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for path in members:
                info = zipfile.ZipInfo(path.relative_to(stage).as_posix(), date_time=ZIP_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                with open(path, 'rb') as src, zf.open(info, 'w') as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)

        # Verify the zip against the manifest by reading it back.
        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
            for entry in manifest_files:
                if entry['path'] not in names:
                    raise RuntimeError('Zip is missing ' + entry['path'])
                digest = hashlib.sha256(zf.read(entry['path'])).hexdigest()
                if digest != entry['sha256']:
                    raise RuntimeError('Zip member differs from manifest: ' + entry['path'])
            if zf.testzip() is not None:
                raise RuntimeError('Zip CRC check failed')

        zip_sha = sha256_file(zip_path)
        sums = REPO / 'scripts' / 'demo_assets.sha256'
        write_text_exact(sums, f'{zip_sha}  {ZIP_NAME}\n')

        markers = [b'\\Users\\', b'/Users/']
        user = os.environ.get('USERNAME', '')
        if user:
            markers.append(user.encode('utf-8'))
        hits = scan_for_personal_paths(stage, markers)
        print(f'Zip: {zip_path}')
        print(f'Size: {zip_path.stat().st_size} bytes')
        print(f'SHA-256: {zip_sha}')
        print(f'Files: {len(manifest_files)} (plus manifest.json and README.txt)')
        for kind, name in report:
            print(f'  {kind}: {name}')
        print('Personal-path scan (markers: \\Users\\, /Users/, current user name):')
        if hits:
            for name, found in hits.items():
                print(f'  HIT {name}: {found}')
        else:
            print('  no hits')
        return 0 if not hits else 2
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--adapter')
    parser.add_argument('--state')
    parser.add_argument('--out')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    return build(args)


if __name__ == '__main__':
    sys.exit(main())
