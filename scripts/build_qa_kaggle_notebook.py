"""Build a self contained Kaggle notebook for synthetic grounded QA training."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    cells = []

    def markdown(source):
        cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': source})

    def code(source):
        cells.append({'cell_type': 'code', 'metadata': {}, 'execution_count': None,
                      'outputs': [], 'source': source})

    markdown("""# TenderAI grounded question answering

Run on Kaggle with GPU and Internet enabled. This experiment trains a new
adapter for answering questions from supplied evidence. The existing requirement
extraction adapter is a separate artifact. The data is synthetic and split by
procedure. Real held out tender questions still need separate evaluation.
""")
    code("""import os, subprocess, sys
os.chdir('/kaggle/working')
os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'
subprocess.run(['nvidia-smi'], check=True)
""")
    code("""subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q',
    'transformers==4.57.6', 'peft==0.18.1', 'accelerate>=1.0,<2', 'bitsandbytes>=0.45,<1'])
""")
    for path, dest in [('finetune/qa_data.py', 'qa_data.py'),
                       ('finetune/train.py', 'train.py'),
                       ('finetune/qa_evaluate.py', 'qa_evaluate.py')]:
        content = (ROOT / path).read_text()
        code(f"from pathlib import Path\nPath({dest!r}).write_text({content!r}, encoding='utf-8')")
    markdown('## Generate synthetic data and check procedure separation')
    code("""import json
from qa_data import generate
generate('qa_data')
splits = {name: [json.loads(s) for s in Path(f'qa_data/{name}.jsonl').read_text().splitlines()]
          for name in ('train', 'valid', 'test')}
ids = {name: {r['metadata']['procedure'] for r in rows} for name, rows in splits.items()}
assert not (ids['train'] & ids['valid'] or ids['train'] & ids['test'] or ids['valid'] & ids['test'])
print({k: len(v) for k, v in splits.items()})
""")
    markdown('## Train QLoRA on one GPU')
    code("""subprocess.check_call([sys.executable, 'train.py', '--data', 'qa_data',
    '--train-file', 'train.jsonl', '--output', 'qa_adapter',
    '--epochs', '2', '--batch', '2', '--grad-accum', '8'])
""")
    markdown('## Compare base and adapter on the same synthetic test examples')
    code("""subprocess.check_call([sys.executable, 'qa_evaluate.py', '--limit', '40'])
""")
    markdown('## Package results and adapter')
    code("""import shutil
shutil.make_archive('tenderai_qa_results', 'zip', root_dir='.', base_dir='qa_results')
shutil.make_archive('tenderai_qa_adapter', 'zip', root_dir='.', base_dir='qa_adapter')
print('Download the two ZIP files and qa_adapter/run_info.json from the Output panel.')
""")
    notebook = {'cells': cells, 'metadata': {'kernelspec': {'display_name': 'Python 3',
                'language': 'python', 'name': 'python3'}}, 'nbformat': 4, 'nbformat_minor': 4}
    (ROOT / 'scripts/kaggle_qa_training.ipynb').write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + '\n')


if __name__ == '__main__':
    main()
