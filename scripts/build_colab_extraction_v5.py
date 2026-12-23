"""Build the allowlisted V5 Colab archive using the V4 integrity checks."""
import argparse
import hashlib
import json
import os
import pathlib
import stat
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import build_colab_extraction_v4 as v4

PREFIX = 'tenderai-v5/'
MODULES = ('__init__.py', 'train.py', 'evaluate.py', 'compare.py', 'fewshot.py',
           'metrics.py', 'schema.py', 'train_v5.py', 'training_state_v4.py', 'training_state_v5.py', 'colab_evaluate_v4.py')
SOURCES = {f'finetune/{name}': f'finetune/{name}' for name in MODULES}
SOURCES.update({f'data/finetune/v4/{name}.jsonl': f'data/finetune/v4/{name}.jsonl'
                for name in v4.SPLITS})
SOURCES['colab_extraction_v5.ipynb'] = 'finetune/colab_extraction_v5.ipynb'
GENERATED = {'requirements-colab.txt': v4.REQUIREMENTS}
MANIFEST = v4.MANIFEST


def validate_files(files):
    if set(files) != set(SOURCES) | set(GENERATED):
        raise ValueError('Unexpected archive files')
    if files['requirements-colab.txt'] != v4.REQUIREMENTS:
        raise ValueError('Unexpected requirements')
    for name, data in files.items():
        if len(data) > v4.MAX_FILE_BYTES or v4.SECRET.search(data):
            raise ValueError(f'Oversized file or credential pattern: {name}')
    notebook = json.loads(files['colab_extraction_v5.ipynb'])
    if notebook.get('nbformat') != 4 or not isinstance(notebook.get('cells'), list):
        raise ValueError('Invalid notebook')
    if any(c.get('outputs') or c.get('execution_count') is not None for c in notebook['cells']):
        raise ValueError('Notebook must have no outputs')
    counts = v4.validate_splits(files)
    if counts != {'train': 2010, 'valid': 46, 'test_synthetic': 46}:
        raise ValueError(f'Unexpected split counts: {counts}')
    return counts


def verify_archive(path):
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        names = [e.filename for e in entries]
        expected = {PREFIX + name for name in set(SOURCES) | set(GENERATED) | {MANIFEST}}
        if len(names) != len(set(names)) or set(names) != expected:
            raise ValueError('Unexpected archive entries')
        if any(e.file_size > v4.MAX_FILE_BYTES or stat.S_ISLNK(e.external_attr >> 16) for e in entries):
            raise ValueError('Unsafe archive entry')
        files = {n[len(PREFIX):]: archive.read(n) for n in names if n != PREFIX + MANIFEST}
        manifest = json.loads(archive.read(PREFIX + MANIFEST))
    if manifest != v4.manifest_for(files):
        raise ValueError('Checksum manifest mismatch')
    return validate_files(files)


def build_archive(root, output):
    root, output = pathlib.Path(root).resolve(), pathlib.Path(output)
    if output.exists():
        raise FileExistsError(output)
    files = {name: v4.safe_source(root, source) for name, source in SOURCES.items()}
    files.update(GENERATED)
    counts = validate_files(files)
    files[MANIFEST] = (json.dumps(v4.manifest_for(files), sort_keys=True, indent=2) + '\n').encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, suffix='.zip', delete=False) as tmp:
        temporary = pathlib.Path(tmp.name)
    try:
        with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, data in sorted(files.items()):
                entry = zipfile.ZipInfo(PREFIX + name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | 0o644) << 16
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, data, compresslevel=9)
        verify_archive(temporary)
        os.link(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--output', type=pathlib.Path, default=ROOT / 'outputs/tenderai-v5-colab.zip')
    group.add_argument('--verify', type=pathlib.Path)
    args = parser.parse_args()
    if args.verify:
        print('Verified', args.verify, verify_archive(args.verify))
    else:
        print('Built', args.output, build_archive(ROOT, args.output),
              'SHA256', hashlib.sha256(args.output.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
