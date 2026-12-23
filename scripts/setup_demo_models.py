"""Helper for scripts/setup_demo.ps1: model downloads and integrity checks.

Subcommands (run with the TenderAI venv Python, from any directory):
  models --cache DIR        public MiniLM embedding and cross-encoder snapshots
  qwen --dest DIR           pinned Qwen2.5-3B-Instruct safetensors and small files
  verify-pins --req FILE --path DIR [--path DIR ...]
                            every name==version pin is installed in the given paths
  verify-derived --path DIR resharded model matches its reshard_manifest.json

Only the listed files are downloaded (no ONNX, OpenVINO, PyTorch .bin or TF files).
No telemetry: huggingface_hub is called with explicit revisions and local targets.
"""
import argparse
import importlib.metadata
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

EMBED_REPO, EMBED_REV = 'sentence-transformers/all-MiniLM-L6-v2', '1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
CROSS_REPO, CROSS_REV = 'cross-encoder/ms-marco-MiniLM-L-6-v2', '233902d25c440f23af6f7d6e94d2946bac0bee0a'
QWEN_REPO, QWEN_REV = 'Qwen/Qwen2.5-3B-Instruct', 'aa8e72537993ba99e69dfaafa59ed015b17504d1'

EMBED_FILES = ['*.safetensors', 'config.json', 'config_sentence_transformers.json', 'data_config.json',
               'modules.json', 'sentence_bert_config.json', '1_Pooling/config.json', 'tokenizer.json',
               'tokenizer_config.json', 'special_tokens_map.json', 'vocab.txt']
CROSS_FILES = ['*.safetensors', 'config.json', 'tokenizer.json', 'tokenizer_config.json',
               'special_tokens_map.json', 'vocab.txt']
QWEN_FILES = ['*.safetensors', 'model.safetensors.index.json', 'config.json', 'generation_config.json',
              'tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt', 'LICENSE']


def _download(repo, revision, files, **target):
    from huggingface_hub import snapshot_download
    return pathlib.Path(snapshot_download(repo_id=repo, revision=revision, allow_patterns=files, **target))


def cmd_models(args):
    cache = pathlib.Path(args.cache)
    from huggingface_hub.file_download import are_symlinks_supported
    for repo, rev, files in ((EMBED_REPO, EMBED_REV, EMBED_FILES), (CROSS_REPO, CROSS_REV, CROSS_FILES)):
        # Settle the symlink check before the parallel download. Otherwise a second thread can
        # assume support during the check and fail with WinError 1314 on Windows.
        are_symlinks_supported(cache / ('models--' + repo.replace('/', '--')))
        snap = _download(repo, rev, files, cache_dir=str(cache))
        if not (snap / 'config.json').is_file() or not any(snap.glob('*.safetensors')):
            raise SystemExit(f'Incomplete model snapshot: {snap}')
        # Offline loading by repo name resolves refs/main; write it without symlinks.
        refs = cache / ('models--' + repo.replace('/', '--')) / 'refs'
        refs.mkdir(parents=True, exist_ok=True)
        (refs / 'main').write_text(rev, encoding='ascii')
        print(f'OK model {repo} at {rev}', flush=True)


def cmd_qwen(args):
    from finetune.training_state_v5 import verify_snapshot
    dest = pathlib.Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    _download(QWEN_REPO, QWEN_REV, QWEN_FILES, local_dir=str(dest))
    verify_snapshot(dest)  # raises ValueError on any missing or changed pinned file
    print(f'OK pinned base snapshot verified: {dest}', flush=True)


def _norm(name):
    return re.sub(r'[-_.]+', '-', name).lower()


def cmd_verify_pins(args):
    wanted = {}
    for line in pathlib.Path(args.req).read_text(encoding='ascii').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        name, version = line.split('==', 1)
        wanted[_norm(name)] = (name, version)
    found = {}
    for path in args.path:
        for dist in importlib.metadata.distributions(path=[path]):
            found.setdefault(_norm(dist.metadata['Name']), dist.version)
    bad = [f'{name}=={v} (found {found.get(key, "missing")})'
           for key, (name, v) in sorted(wanted.items()) if found.get(key) != v]
    if bad:
        print('Pins not satisfied: ' + '; '.join(bad))
        raise SystemExit(1)
    print(f'OK {len(wanted)} pins installed in {", ".join(args.path)}')


def cmd_verify_derived(args):
    from finetune.reshard_v8 import verify_derived
    manifest = verify_derived(pathlib.Path(args.path))
    print(f'OK resharded model verified ({manifest["tensor_count"]} tensors)')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('models'); p.add_argument('--cache', required=True); p.set_defaults(fn=cmd_models)
    p = sub.add_parser('qwen'); p.add_argument('--dest', required=True); p.set_defaults(fn=cmd_qwen)
    p = sub.add_parser('verify-pins'); p.add_argument('--req', required=True)
    p.add_argument('--path', action='append', required=True); p.set_defaults(fn=cmd_verify_pins)
    p = sub.add_parser('verify-derived'); p.add_argument('--path', required=True)
    p.set_defaults(fn=cmd_verify_derived)
    args = parser.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
