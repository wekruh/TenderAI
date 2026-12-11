"""Build tenderai_finetune_kaggle.zip (code + data/finetune) for upload as a Kaggle dataset.

Usage: python finetune/package_kaggle.py [output.zip]
"""
import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main(out):
    files = sorted(p for p in (ROOT / 'finetune').glob('*.py')) + sorted((ROOT / 'data/finetune').glob('*.jsonl'))
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(ROOT).as_posix())
    print(out, len(files), 'files')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'tenderai_finetune_kaggle.zip')
