"""Freeze CPU-only MiniLM nearest demonstrations without evaluation labels."""
import argparse
import json
import os
from pathlib import Path
import sys

os.environ['CUDA_VISIBLE_DEVICES'] = ''
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.adaptive_fewshot import canonical_digest, digest_text, input_text, select, shingles


def read(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def main():
    import psutil
    if os.name == 'nt':
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('model', 'train', 'real', 'synthetic', 'out'):
        p.add_argument('--' + name, required=True, type=Path)
    args = p.parse_args()
    if args.model.name != '1110a243fdf4706b3f48f1d95db1a4f5529b4d41':
        p.error('Pinned cached MiniLM revision required')
    if canonical_digest(args.train) != '78a55932683f184b39302ad9024afbb86f82312f597ad3aebf9627b5888a9100':
        p.error('Frozen V4 training corpus required')
    if canonical_digest(args.real) != 'ba259d5bd26d2b66ce013287c2e8783879a61d3b7689f3cb11983b804b869ca3':
        p.error('Frozen real development input required')
    if canonical_digest(args.synthetic) != '8e35b7f95a64a64871a077231ce762349090335b5b43f17afbc9d99fbb20b1a2':
        p.error('Frozen synthetic development input required')
    train = read(args.train)
    if len(train) != 2010 or any(not r.get('metadata', {}).get('origin', '').startswith('synthetic') for r in train):
        p.error('Expected 2010 synthetic training examples')
    # Only user messages are passed to the encoder for queries.
    queries = [input_text(r) for path in (args.real, args.synthetic) for r in read(path)]
    import torch
    import torch.nn.functional as F
    from transformers import AutoModel, AutoTokenizer
    torch.set_num_threads(1)
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    model = AutoModel.from_pretrained(str(args.model), local_files_only=True).eval()
    def encode(texts):
        vectors = []
        for start in range(0, len(texts), 32):
            batch = tok(texts[start:start+32], padding=True, truncation=True, max_length=256, return_tensors='pt')
            with torch.inference_mode():
                hidden = model(**batch).last_hidden_state
                mask = batch['attention_mask'].unsqueeze(-1)
                pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
                vectors.append(F.normalize(pooled, p=2, dim=1))
        return torch.cat(vectors)
    vectors = encode([input_text(r) for r in train])
    scores = encode(queries) @ vectors.T
    grams = [shingles(input_text(r)) for r in train]
    result = {}
    for query, score in zip(queries, scores):
        picks = select(query, train, score, grams, k=2)
        if len(picks) != 2:
            raise ValueError('Two distinct eligible demonstrations required')
        result[digest_text(query)] = [{'index': i, 'input_sha256': digest_text(input_text(train[i])),
                                       'similarity': round(float(score[i]), 7)} for i in picks]
    manifest = {'encoder_revision': args.model.name, 'train_sha256': canonical_digest(args.train),
                'k': 2, 'selection': 'mean-pooled normalized MiniLM cosine; stable index ties; 5gram containment exclusion',
                'queries': result}
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2)
    print('Frozen queries', len(result))


if __name__ == '__main__':
    main()
