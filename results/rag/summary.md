# RAG experiment results

- date: 2026-12-10
- evaluation cases: 21
- human-verified cases: 0
- retrieval cases (with page evidence): 10
- chunks indexed: {'fixed': 1500, 'section': 1641}
- python: 3.13.16
- machine: Linux-6.18.55+-x86_64-with-glibc2.39

## Chunking (dense only)

| Config | recall@1 | recall@3 | recall@5 | mrr@5 | seconds_per_query |
|---|---:|---:|---:|---:|---:|
| dense_fixed | 0.100 | 0.700 | 0.700 | 0.383 | 0.050 |
| dense_section | 0.150 | 0.550 | 0.550 | 0.400 | 0.026 |

## Advanced RAG vs baseline

| Config | recall@1 | recall@3 | recall@5 | mrr@5 | seconds_per_query |
|---|---:|---:|---:|---:|---:|
| dense_fixed | 0.100 | 0.700 | 0.700 | 0.383 | 0.050 |
| hybrid_fixed | 0.600 | 0.850 | 0.850 | 0.717 | 0.141 |
| hybrid_parent_fixed | 0.600 | 0.850 | 0.850 | 0.717 | 0.145 |

## Reranking before / after

| Config | recall@1 | recall@3 | recall@5 | mrr@5 | seconds_per_query |
|---|---:|---:|---:|---:|---:|
| hybrid_parent_fixed | 0.600 | 0.850 | 0.850 | 0.717 | 0.145 |
| hybrid_parent_rerank_fixed | 0.350 | 0.650 | 0.750 | 0.542 | 0.521 |

## Chunking (full pipeline)

| Config | recall@1 | recall@3 | recall@5 | mrr@5 | seconds_per_query |
|---|---:|---:|---:|---:|---:|
| hybrid_parent_rerank_fixed | 0.350 | 0.650 | 0.750 | 0.542 | 0.521 |
| hybrid_parent_rerank_section | 0.450 | 0.650 | 0.850 | 0.628 | 0.283 |

## Prompt configurations (full pipeline, top pages)

| Prompt | n | answer_point_coverage | cites_gold_page | unsupported_citation_rate | insufficient_handling | json_valid |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 11 | 0.367 | 0.100 | 0.091 | 0.727 | 0.000 |
| advanced | 11 | 0.233 | 0.500 | 0.000 | 0.909 | 0.909 |

Answer-point coverage is a token-overlap heuristic; check `generation_predictions.jsonl` by hand before reporting.

**Preliminary:** fewer than 20 evaluation cases are human-verified.

## Prompt configurations, re-scored (strict citations)

Same saved outputs; citations must name a retrieved document and page.

| Prompt | n | answer_point_coverage | cites_gold_page | unsupported_citation_rate | insufficient_handling | json_valid |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 11 | 0.367 | 0.100 | 0.091 | 0.727 | 0.000 |
| advanced | 11 | 0.233 | 0.500 | 0.091 | 0.909 | 0.909 |
