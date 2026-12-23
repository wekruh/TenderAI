"""Launch one authorized, resource-monitored V10 smoke or pilot job."""
import argparse
import json
import math
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.qa_v10_data import digest
from scripts import monitor_gpu_job as monitor


def verify_smoke(path, hashes):
    path = Path(path)
    spec = json.loads((path / 'spec.json').read_text(encoding='utf8'))
    info = json.loads((path / 'run_info.json').read_text(encoding='utf8'))
    if (spec.get('mode') != 'smoke' or spec.get('smoke_selection') != 'longest-first' or
            spec.get('data_hashes') != hashes or
            info.get('steps') != 2 or info.get('nonzero_lora_b') is not True or
            not all(math.isfinite(info.get(k, float('nan')))
                                              for k in ('train_loss', 'eval_loss')) or
            digest(path / 'adapter/adapter_model.safetensors') != info.get('adapter_sha256')):
        raise ValueError('A successful matching two-step smoke is required')
    for name, expected in spec.get('code_sha256', {}).items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or digest(path) != expected:
            raise ValueError('Code changed since smoke')
    if not spec.get('code_sha256'):
        raise ValueError('Missing smoke code hashes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('data', 'hashes', 'base', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--hashes-sha256', required=True, help='Externally approved hash manifest digest')
    parser.add_argument('--mode', required=True, choices=('smoke', 'pilot'))
    parser.add_argument('--smoke-result', type=Path)
    parser.add_argument('--authorize-training', action='store_true')
    args = parser.parse_args()
    if not args.authorize_training:
        parser.error('Explicit training authorization required')
    if len(args.hashes_sha256) != 64 or digest(args.hashes) != args.hashes_sha256.lower():
        parser.error('Hash manifest digest mismatch')
    hashes = json.loads(args.hashes.read_text(encoding='utf8'))
    if args.mode == 'pilot':
        if not args.smoke_result:
            parser.error('Pilot requires --smoke-result')
        verify_smoke(args.smoke_result, hashes)
    output = args.output.resolve()
    log = output.with_name(output.name + '.monitor.jsonl')
    if output.exists() or log.exists() or output.is_relative_to(ROOT) or not output.parent.is_dir():
        parser.error('Output and monitor log must be new and outside the repository')
    os.environ.update(TENDERAI_V10_MONITORED='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                      HF_DATASETS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                      ANONYMIZED_TELEMETRY='FALSE', DO_NOT_TRACK='1', OMP_NUM_THREADS='1',
                      MKL_NUM_THREADS='1', TOKENIZERS_PARALLELISM='false', PYTHONUTF8='1',
                      PYTORCH_CUDA_ALLOC_CONF='max_split_size_mb:128,garbage_collection_threshold:0.8')
    os.chdir(ROOT)
    command = [sys.executable, '-m', 'finetune.train_v10', '--data', str(args.data.resolve()),
               '--hashes', str(args.hashes.resolve()), '--base', str(args.base.resolve()),
               '--output', str(output), '--mode', args.mode, '--authorize-training']
    original = monitor.stop_reason
    monitor.stop_reason = lambda sample, now: ('system RAM' if sample['ram_percent'] >= 90
                                               else original(sample, now))
    sys.argv = ['monitor', '--duration-minutes', '15' if args.mode == 'smoke' else '45',
                '--log', str(log), '--disk', str(output.parent), '--', *command]
    return monitor.main()


if __name__ == '__main__':
    raise SystemExit(main())
