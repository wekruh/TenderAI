# RAG experiment results

- date: 2026-12-12
- evaluation cases: 30
- human-verified cases: 0
- retrieval cases (with page evidence): 19
- chunks indexed: {'fixed': 2636, 'section': 2730}
- generation retrieval configs: hybrid_parent_rerank_fixed, hybrid_parent_fixed_scoped
- python: 3.13.16
- machine: Linux-6.18.55+-x86_64-with-glibc2.39

## Chunking (dense only)

| Config | recall@1 | recall@3 | recall@5 | mrr@5 | seconds_per_query |
|---|---:|---:|---:|---:|---:|
| dense_fixed | 0.210 | 0.526 | 0.579 | 0.355 | 0.066 |
| dense_section | 0.237 | 0.447 | 0.526 | 0.392 | 0.042 |

## Advanced RAG vs baseline

| Config | recall@1 | recall@3 | recall@5 | mrr@5 | seconds_per_query |
|---|---:|---:|---:|---:|---:|
| dense_fixed | 0.210 | 0.526 | 0.579 | 0.355 | 0.066 |
| hybrid_fixed | 0.421 | 0.658 | 0.658 | 0.526 | 0.260 |
| hybrid_parent_fixed | 0.421 | 0.658 | 0.658 | 0.526 | 0.258 |

## Reranking before / after

| Config | recall@1 | recall@3 | recall@5 | mrr@5 | seconds_per_query |
|---|---:|---:|---:|---:|---:|
| hybrid_parent_fixed | 0.421 | 0.658 | 0.658 | 0.526 | 0.258 |
| hybrid_parent_rerank_fixed | 0.342 | 0.553 | 0.605 | 0.461 | 0.682 |

## Chunking (full pipeline)

| Config | recall@1 | recall@3 | recall@5 | mrr@5 | seconds_per_query |
|---|---:|---:|---:|---:|---:|
| hybrid_parent_rerank_fixed | 0.342 | 0.553 | 0.605 | 0.461 | 0.682 |
| hybrid_parent_rerank_section | 0.447 | 0.553 | 0.553 | 0.517 | 0.336 |

## Scope filter (procedure named in the question)

| Config | recall@1 | recall@3 | recall@5 | mrr@5 | seconds_per_query |
|---|---:|---:|---:|---:|---:|
| hybrid_parent_fixed | 0.421 | 0.658 | 0.658 | 0.526 | 0.258 |
| hybrid_parent_fixed_scoped | 0.474 | 0.658 | 0.684 | 0.581 | 0.074 |
| hybrid_parent_rerank_fixed | 0.342 | 0.553 | 0.605 | 0.461 | 0.682 |
| hybrid_parent_rerank_fixed_scoped | 0.395 | 0.658 | 0.711 | 0.539 | 0.158 |

## Cross-encoder scores

| Config | reranked hits | non-finite scores |
|---|---:|---:|
| hybrid_parent_rerank_fixed | 285 | 0 |
| hybrid_parent_rerank_section | 285 | 0 |
| hybrid_parent_rerank_fixed_scoped | 285 | 0 |

## Prompt configurations (retrieval config · prompt, top pages)

| Config · prompt | n | answer_point_coverage | cites_gold_page | unsupported_citation_rate | insufficient_handling | json_valid | hidden_by_support_check |
|---|---:|---:|---:|---:|---:|---:|---:|
| hybrid_parent_rerank_fixed · baseline | 20 | 0.395 | 0.105 | 0.200 | 0.850 | 0.000 | 1.000 |
| hybrid_parent_rerank_fixed · advanced | 20 | 0.153 | 0.263 | 0.200 | 1.000 | 0.850 | 0.300 |
| hybrid_parent_fixed_scoped · baseline | 20 | 0.368 | 0.053 | 0.200 | 0.850 | 0.000 | 1.000 |
| hybrid_parent_fixed_scoped · advanced | 20 | 0.206 | 0.474 | 0.050 | 0.950 | 0.900 | 0.350 |

Answer-point coverage is a token-overlap heuristic; check `generation_predictions.jsonl` by hand before reporting.

**Preliminary:** fewer than 20 evaluation cases are human-verified.

## Prompt configurations, re-scored (strict citations)

Same saved outputs; citations must name a retrieved document and page.

| Prompt | n | answer_point_coverage | cites_gold_page | unsupported_citation_rate | insufficient_handling | json_valid | hidden_by_support_check |
|---|---:|---:|---:|---:|---:|---:|---:|
| hybrid_parent_fixed_scoped · baseline | 20 | 0.368 | 0.053 | 0.200 | 0.850 | 0.000 | – |
| hybrid_parent_fixed_scoped · advanced | 20 | 0.206 | 0.474 | 0.050 | 0.950 | 0.900 | – |
| hybrid_parent_rerank_fixed · baseline | 20 | 0.395 | 0.105 | 0.200 | 0.850 | 0.000 | – |
| hybrid_parent_rerank_fixed · advanced | 20 | 0.153 | 0.263 | 0.500 | 1.000 | 0.850 | – |
