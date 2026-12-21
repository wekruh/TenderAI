"""Optional offline CPU intent comparison. Run under the caller's resource guard.

The thresholds are experimental and require validation on held-out questions.
"""
import argparse
import json
import os
from pathlib import Path
import re

from app.stage17_intent import _SPECS, _clean, _compatible, _descriptor, _safe, rule_route


def choose(question, scores):
    """Apply scope-independent routing checks to prototype similarity scores."""
    q = _clean(question)
    if not _safe(q) or set(scores) != set(_SPECS):
        return None
    ranked = sorted(scores, key=scores.get, reverse=True)
    best, second = ranked[:2]
    if scores[best] < 0.45 or scores[best] - scores[second] < 0.08:
        return None
    literal = rule_route(question)
    if literal and literal["intent"] != best:
        return None
    if not _compatible(best, q):
        return None
    if best == "award_page" and not re.search(r"\bpages?\b", q):
        return None
    if best == "contract_dates" and re.search(r"\bduration\b|\bhow long\b", q):
        return None
    return _descriptor(best, q)


class LocalRouter:
    def __init__(self, model_path):
        path = Path(model_path).resolve(strict=True)
        if not path.is_dir() or not list(path.glob("*.safetensors")):
            raise ValueError("A local directory with safetensors weights is required")
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                          HF_DATASETS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
        import torch
        from transformers import AutoModel, AutoTokenizer

        torch.set_num_threads(1)
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(
            str(path), local_files_only=True, trust_remote_code=False)
        self.model = AutoModel.from_pretrained(
            str(path), local_files_only=True, trust_remote_code=False,
            use_safetensors=True).to("cpu").eval()
        self.keys = [key for key, (_, examples) in _SPECS.items() for _ in examples]
        self.prototypes = self.embed([example for _, examples in _SPECS.values() for example in examples])

    def embed(self, texts):
        torch = self.torch
        batch = self.tokenizer(texts, padding=True, truncation=True, max_length=128,
                               return_tensors="pt")
        with torch.inference_mode():
            hidden = self.model(**batch).last_hidden_state
            mask = batch["attention_mask"].unsqueeze(-1).to(hidden.dtype)
            pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
            return torch.nn.functional.normalize(pooled, p=2, dim=1)

    def route(self, questions):
        vectors = self.embed([_clean(q) for q in questions])
        similarities = (vectors @ self.prototypes.T).tolist()
        results = []
        for q, row in zip(questions, similarities):
            scores = {}
            for key, score in zip(self.keys, row):
                scores[key] = max(scores.get(key, -1.0), score)
            results.append(choose(q, scores))
        return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.input.stat().st_size > 16 * 1024**2:
        raise ValueError("Input exceeds size limit")
    router = LocalRouter(args.model)
    with args.input.open(encoding="utf8") as inp, args.output.open("x", encoding="utf8") as out:
        batch = []

        def flush():
            if not batch:
                return
            for row, intent in zip(batch, router.route([r["question"] for r in batch])):
                out.write(json.dumps({"id": row["id"], "question": row["question"], "intent": intent},
                                     ensure_ascii=False) + "\n")
            batch.clear()

        for line in inp:
            row = json.loads(line)
            if not isinstance(row.get("id"), str) or not isinstance(row.get("question"), str):
                raise ValueError("Each row requires string id and question")
            if len(row["question"]) > 4096:
                raise ValueError("Question exceeds size limit")
            batch.append(row)
            if len(batch) == 8:
                flush()
        flush()


if __name__ == "__main__":
    main()
