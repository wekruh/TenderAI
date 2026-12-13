"""Zip every tracked file of the repository for upload as a Kaggle dataset (combined run 2).

Usage: python scripts/package_kaggle_run.py [tenderai_run2_kaggle.zip]
PDFs and model weights are not tracked, so they are not in the zip: the notebook downloads the PDFs.
"""
import pathlib
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main(out):
    files = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, check=True, capture_output=True).stdout.decode().split('\0')
    files = [f for f in files if f and (ROOT / f).is_file()]
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(ROOT / f, f)
    print(out, len(files), 'files', round(pathlib.Path(out).stat().st_size / 1e6, 1), 'MB')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'tenderai_run2_kaggle.zip')
