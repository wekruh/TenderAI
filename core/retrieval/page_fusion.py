"""Experimental page-level fusion for already scoped chunk scores."""
import math

from .experimental_ranker import reciprocal_rank_fusion


def page_fusion(rows, lexical_scores, dense_scores, k=5):
    """Fuse independent page rankings using the best chunk score per page.

    Caller must scope rows before computing scores. No source metadata is inferred.
    Ties use the original row order for reproducibility.
    """
    if len(rows) != len(lexical_scores) or len(rows) != len(dense_scores):
        raise ValueError('Scores must align with rows')
    if k <= 0:
        return []
    def best_pages(scores, positive_only):
        best = {}
        for i, (row, score) in enumerate(zip(rows, scores)):
            score = float(score)
            if not math.isfinite(score):
                raise ValueError('Nonfinite score')
            if positive_only and score <= 0:
                continue
            key = (row['document'], row['page'])
            if key not in best or score > best[key][0]:
                best[key] = (score, i)
        return sorted(best.values(), key=lambda x: (-x[0], x[1]))
    lexical = best_pages(lexical_scores, True)
    dense = best_pages(dense_scores, False)
    # Fuse page identities, keeping the best dense passage as the returned context.
    def keys(ranking):
        return [(rows[i]['document'], rows[i]['page']) for _, i in ranking]
    lex_keys, dense_keys = keys(lexical), keys(dense)
    all_keys = list(dict.fromkeys(lex_keys + dense_keys))
    indices = {key: i for i, key in enumerate(all_keys)}
    order = reciprocal_rank_fusion([indices[p] for p in lex_keys], [indices[p] for p in dense_keys])
    representatives = dict(zip(dense_keys, (i for _, i in dense)))
    representatives.update({key: i for key, (_, i) in zip(lex_keys, lexical) if key not in representatives})
    return [rows[representatives[all_keys[i]]] for i in order[:k]]
