"""Run a bounded English PDF QA diagnostic with the local pinned base model."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.generation.answer import generate_answer
from core.models.local_model import LocalModel
from scripts.evaluate_real_extraction_v5 import REVISION


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-path', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--cases', nargs='+', default=['D02', 'D05', 'D06'])
    args = parser.parse_args()
    if args.model_path.resolve().name != REVISION:
        parser.error('Pinned snapshot required')
    import torch
    from pypdf import PdfReader
    from rank_bm25 import BM25Okapi
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    cases = [json.loads(line) for line in (ROOT / 'data/eval/eval_cases.jsonl').read_text(encoding='utf-8').splitlines()]
    manifest = json.loads((ROOT / 'docs/SOURCE_DOCUMENTS.json').read_text(encoding='utf-8'))
    sources = {Path(item['path']).stem: item for item in manifest}
    model = LocalModel(adapter=None, device='cuda')
    model.tokenizer = AutoTokenizer.from_pretrained(str(args.model_path), local_files_only=True)
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
                               bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
    model.model = AutoModelForCausalLM.from_pretrained(str(args.model_path), local_files_only=True,
                                                       quantization_config=quant, device_map={'': 0}).eval()
    rows = []
    for case in cases:
        if case['id'] not in args.cases:
            continue
        name = case['evidence'][0]['document']
        source = sources[name]
        path = ROOT / source['path']
        if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
            raise ValueError('PDF checksum mismatch')
        pages = [p.extract_text() or '' for p in PdfReader(path).pages]
        tokens = lambda text: re.findall(r'\w+', text.lower())
        ranking = BM25Okapi([tokens(p) for p in pages]).get_scores(tokens(case['question']))
        top = sorted(range(len(pages)), key=lambda i: ranking[i], reverse=True)[:5]
        hits = [{'document_id': source['sha256'], 'page': i + 1, 'context': pages[i]} for i in top]
        answer = generate_answer(model, case['question'], hits, prompt='advanced', max_new_tokens=220)
        rows.append({'id': case['id'], 'question': case['question'], 'document': name,
                     'retrieved_pages': [i + 1 for i in top],
                     'gold_pages': [e['page'] for e in case['evidence']], 'answer': answer})
        print(case['id'], 'unsupported', answer['unsupported'], flush=True)
    with args.out.open('x', encoding='utf-8') as out:
        json.dump({'scope': 'PDF page BM25 within known document, base NF4, application answer guard',
                   'rows': rows}, out, indent=2, ensure_ascii=False)


if __name__ == '__main__':
    main()
