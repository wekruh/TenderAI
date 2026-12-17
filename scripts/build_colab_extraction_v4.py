"""Build and verify the allowlisted English V4 Colab upload archive.

Usage:
    python scripts/build_colab_extraction_v4.py
    python scripts/build_colab_extraction_v4.py --verify outputs/tenderai-v4-colab.zip
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import stat
import tempfile
import zipfile
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.schema import SYSTEM_PROMPT, validate_target
from finetune.synthetic_v3 import contains_turkish_markers

PREFIX = 'tenderai-v4/'
MODULES = ('__init__.py', 'train.py', 'evaluate.py', 'compare.py', 'fewshot.py',
           'metrics.py', 'schema.py', 'train_v4.py', 'training_state_v4.py', 'colab_evaluate_v4.py')
SPLITS = ('train', 'valid', 'test_synthetic')
SOURCES = {f'finetune/{name}': f'finetune/{name}' for name in MODULES}
SOURCES.update({f'data/finetune/v4/{name}.jsonl': f'data/finetune/v4/{name}.jsonl'
                for name in SPLITS})
SOURCES['colab_extraction_v4.ipynb'] = 'finetune/colab_extraction_v4.ipynb'
REQUIREMENTS = (b'transformers==4.57.6\npeft==0.18.1\naccelerate==1.12.0\n'
                b'bitsandbytes==0.49.1\nhuggingface-hub==0.36.0\n')
MANIFEST = 'SHA256SUMS.json'
GENERATED = {'requirements-colab.txt': REQUIREMENTS}
SECRET = re.compile(rb'(?:hf_[A-Za-z0-9]{25,}|gh[pousr]_[A-Za-z0-9]{25,}|'
                    rb'sk-(?:proj-)?[A-Za-z0-9_-]{25,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)')
MAX_FILE_BYTES = 10_000_000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_source(root, relative):
    """Only read regular files under the repository, without following symlinks."""
    path = root
    for part in pathlib.PurePosixPath(relative).parts:
        if part in ('..', '/') or not part:
            raise ValueError(f'Unsafe path: {relative}')
        path = path / part
        if path.is_symlink():
            raise ValueError(f'Symlink not allowed: {relative}')
    if not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f'Missing or oversized source: {relative}')
    return path.read_bytes()


def validate_splits(files):
    """Check provenance, schema, English markers and split separation."""
    seen_inputs, seen_templates, counts = {}, {}, {}
    for split in SPLITS:
        path = f'data/finetune/v4/{split}.jsonl'
        rows = [json.loads(line) for line in files[path].decode('utf-8').splitlines() if line.strip()]
        if not rows:
            raise ValueError(f'Empty split: {split}')
        counts[split] = len(rows)
        for row in rows:
            if set(row) != {'messages', 'metadata'}:
                raise ValueError(f'Unexpected row fields in {split}')
            meta, messages = row['metadata'], row['messages']
            if (not isinstance(meta, dict) or
                set(meta) - {'origin', 'family', 'template', 'seed', 'version', 'procedure', 'document', 'page', 'source_kind'} or
                meta.get('origin') not in {'synthetic_template', 'synthetic_handwritten'} or
                not meta.get('template') or meta.get('source_kind', 'synthetic') != 'synthetic'):
                raise ValueError(f'Non-synthetic or unexpected metadata in {split}')
            if ([m.get('role') for m in messages] != ['system', 'user', 'assistant'] or
                any(set(m) != {'role', 'content'} or not isinstance(m['content'], str) for m in messages) or
                messages[0]['content'] != SYSTEM_PROMPT):
                raise ValueError(f'Unexpected message structure in {split}')
            user = messages[1]['content']
            if contains_turkish_markers(user):
                raise ValueError(f'Non-English marker in {split}')
            if validate_target(json.loads(messages[2]['content'])):
                raise ValueError(f'Invalid target in {split}')
            key = re.sub(r'\W+', '', user.casefold())
            template = meta['template']
            for index, value in ((seen_inputs, key), (seen_templates, template)):
                if value in index and index[value] != split:
                    raise ValueError(f'Cross-split overlap in {split}')
                index[value] = split
    return counts


def validate_files(files):
    expected = set(SOURCES) | set(GENERATED)
    if set(files) != expected:
        raise ValueError('Archive file list differs from allowlist')
    if files['requirements-colab.txt'] != REQUIREMENTS:
        raise ValueError('Unexpected Colab requirements')
    for name, data in files.items():
        if len(data) > MAX_FILE_BYTES or SECRET.search(data):
            raise ValueError(f'Oversized file or credential pattern: {name}')
    notebook = json.loads(files['colab_extraction_v4.ipynb'])
    if notebook.get('nbformat') != 4 or not isinstance(notebook.get('cells'), list):
        raise ValueError('Invalid notebook')
    for cell in notebook['cells']:
        if cell.get('outputs') or cell.get('execution_count') is not None:
            raise ValueError('Notebook must have no execution outputs')
    return validate_splits(files)


def manifest_for(files):
    return {name: digest(data) for name, data in sorted(files.items())}


def verify_archive(path):
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        expected = {PREFIX + name for name in set(SOURCES) | set(GENERATED) | {MANIFEST}}
        if len(names) != len(set(names)) or set(names) != expected:
            raise ValueError('Unexpected or duplicate archive entries')
        for entry in entries:
            if entry.file_size > MAX_FILE_BYTES or stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f'Unsafe archive entry: {entry.filename}')
        files = {name[len(PREFIX):]: archive.read(name) for name in names if name != PREFIX + MANIFEST}
        manifest = json.loads(archive.read(PREFIX + MANIFEST))
    if manifest != manifest_for(files):
        raise ValueError('Checksum manifest mismatch')
    return validate_files(files)


def build_archive(root, output):
    root, output = pathlib.Path(root).resolve(), pathlib.Path(output)
    if output.exists():
        raise FileExistsError(output)
    files = {name: safe_source(root, source) for name, source in SOURCES.items()}
    files.update(GENERATED)
    counts = validate_files(files)
    files[MANIFEST] = (json.dumps(manifest_for(files), sort_keys=True, indent=2) + '\n').encode()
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
        # A hard link publishes the verified file without overwriting an existing output.
        os.link(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--output', type=pathlib.Path, default=ROOT / 'outputs/tenderai-v4-colab.zip')
    group.add_argument('--verify', type=pathlib.Path)
    args = parser.parse_args()
    if args.verify:
        print('Verified', args.verify, verify_archive(args.verify))
    else:
        counts = build_archive(ROOT, args.output)
        print('Built', args.output, counts, 'SHA256', digest(args.output.read_bytes()))


if __name__ == '__main__':
    main()
