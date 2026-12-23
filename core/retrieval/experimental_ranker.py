"""Optional CPU page ranking over caller-supplied scoped chunks."""
import math
import re


def tokenize(text):
    return re.findall(r"\w+", text.casefold())


def word_chunks(text, size, overlap):
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("Require size > overlap >= 0")
    words = text.split()
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size - overlap)
            if i == 0 or i + overlap < len(words)]


def reciprocal_rank_fusion(*rankings, constant=60):
    scores = {}
    for ranking in rankings:
        for rank, index in enumerate(ranking, 1):
            scores[index] = scores.get(index, 0.0) + 1.0 / (constant + rank)
    return sorted(scores, key=lambda i: (-scores[i], i))


class ExperimentalRanker:
    """Rows require text, document and page. Caller must enforce scope first."""
    def __init__(self, rows, encoder, reranker=None):
        from rank_bm25 import BM25Okapi
        self.rows = rows
        self.encoder = encoder
        self.reranker = reranker
        self.bm25 = BM25Okapi([tokenize(r["text"]) for r in rows]) if rows else None
        self.vectors = encoder.encode([r["text"] for r in rows], normalize_embeddings=True,
                                      batch_size=16, show_progress_bar=False) if rows else None

    def rank(self, query, method="hybrid", k=5):
        if method not in ("bm25", "semantic", "hybrid", "rerank"):
            raise ValueError("Unknown ranking method")
        if not self.rows or k <= 0:
            return []
        import numpy as np
        count = min(30, len(self.rows))
        lexical = dense = []
        if method != "semantic":
            values = self.bm25.get_scores(tokenize(query))
            lexical = [int(i) for i in np.argsort(-values, kind="stable")[:count] if values[i] > 0]
        if method != "bm25":
            q = self.encoder.encode([query], normalize_embeddings=True, show_progress_bar=False)[0]
            dense = [int(i) for i in np.argsort(-(self.vectors @ q), kind="stable")[:count]]
        order = lexical if method == "bm25" else dense if method == "semantic" else reciprocal_rank_fusion(lexical, dense)[:count]
        if method == "rerank" and order:
            if self.reranker is None:
                raise ValueError("Reranker required")
            values = self.reranker.predict([(query, self.rows[i]["text"]) for i in order],
                                           batch_size=8, show_progress_bar=False)
            if not all(math.isfinite(float(v)) for v in values):
                raise ValueError("Nonfinite reranker output")
            order = [i for _, i in sorted(zip(values, order), key=lambda pair: -float(pair[0]))]
        result, seen = [], set()
        for index in order:
            row = self.rows[index]
            key = row["document"], row["page"]
            if key not in seen:
                seen.add(key)
                result.append(row)
                if len(result) == k:
                    break
        return result
