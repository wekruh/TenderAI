"""Convert the self-contained QA training notebook for Google Colab."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    notebook = json.loads((ROOT / 'scripts/kaggle_qa_training.ipynb').read_text(encoding='utf-8'))
    cells = notebook['cells']
    assert '/kaggle/working' in ''.join(cells[1]['source'])
    cells[0]['source'] = """# TenderAI — Colab QA training

In Colab select Runtime → Change runtime type → GPU, then Run all.
This trains a separate question-answering adapter on synthetic data.
The existing extraction adapter is untouched. GPU availability is not guaranteed.
The final cell downloads a ZIP containing the adapter and synthetic evaluation.
Real tender questions still need separate evaluation.
"""
    cells[1]['source'] = """import os, subprocess, sys
if not os.path.isdir('/content'):
    raise RuntimeError('Open this notebook in Google Colab.')
subprocess.run(['nvidia-smi'], check=True)
os.makedirs('/content/tenderai_qa', exist_ok=True)
os.chdir('/content/tenderai_qa')
os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'
"""
    cells[-1]['source'] = """from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path
from google.colab import files

archive = Path('tenderai_colab_qa.zip')
with ZipFile(archive, 'w', ZIP_DEFLATED) as bundle:
    for directory in ('qa_adapter', 'qa_results'):
        for path in sorted(Path(directory).rglob('*')):
            if path.is_file():
                bundle.write(path, path.as_posix())
print('Downloading', archive)
files.download(str(archive))
"""
    target = ROOT / 'scripts/colab_qa_training.ipynb'
    target.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(target)


if __name__ == '__main__':
    main()
