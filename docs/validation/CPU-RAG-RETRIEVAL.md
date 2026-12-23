# CPU retrieval comparison

The optional `ExperimentalRanker` accepts caller-scoped chunks with
`document`, `page` and `text`. Provide a CPU SentenceTransformer and
an optional CrossEncoder. Call `rank(query, method="hybrid", k=5)`
after enforcing procedure, lot and version filters. Other methods are
`bm25`, `semantic` and `rerank`. The module has no effect on application
defaults. The caller must preserve provenance and supply page context.

The benchmark indexed hash-verified public PDFs using word chunks and
deduplicated ranked results by document and page. Procedure scope was
provided by the development metadata. Gold pages were used for scoring
only. The excerpt diagnostic uses the 22 extraction excerpts as queries,
so its scores are optimistic. A separate comparison used 19 existing
natural questions with evidence. Neither is an independent final test.

## Natural questions

| Words / overlap | Method | Hit@1 | Hit@5 | MRR@5 | Seconds/query |
|---|---|---:|---:|---:|---:|
| 160 / 30 | BM25 | 47.37% | 63.16% | 0.5211 | 0.0008 |
| 160 / 30 | Semantic | 52.63% | 63.16% | 0.5658 | 0.0066 |
| 160 / 30 | Hybrid RRF | 57.89% | 73.68% | 0.6263 | 0.0082 |
| 160 / 30 | Hybrid + rerank | 36.84% | 73.68% | 0.5105 | 0.7542 |
| 320 / 60 | BM25 | 47.37% | 63.16% | 0.5211 | 0.0008 |
| 320 / 60 | Semantic | 42.11% | 52.63% | 0.4649 | 0.0057 |
| 320 / 60 | Hybrid RRF | 47.37% | 73.68% | 0.5658 | 0.0066 |
| 320 / 60 | Hybrid + rerank | 26.32% | 63.16% | 0.4140 | 0.6727 |

The 160-word hybrid had the best first-page ranking in this comparison.
The cross-encoder added latency and reduced MRR. Consider the hybrid
as an opt-in experiment; validate on independent questions before any
default change. The benchmark uses exact vector search and a simple
page deduplication policy. The application has additional scope and
context handling, which needs end-to-end validation.

## Excerpt diagnostic

| Words | Method | Hit@1 | Hit@5 | MRR@5 |
|---|---|---:|---:|---:|
| 160 | BM25 | 90.91% | 100% | 0.9432 |
| 160 | Semantic | 81.82% | 95.45% | 0.8636 |
| 160 | Hybrid | 81.82% | 100% | 0.8864 |
| 160 | Rerank | 81.82% | 100% | 0.8939 |
| 320 | BM25 | 86.36% | 95.45% | 0.9091 |
| 320 | Semantic | 81.82% | 90.91% | 0.8636 |
| 320 | Hybrid | 81.82% | 95.45% | 0.8750 |
| 320 | Rerank | 77.27% | 90.91% | 0.8409 |

## Reproduction and evidence

Model revisions were `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`
for all-MiniLM-L6-v2 and
`233902d25c440f23af6f7d6e94d2946bac0bee0a` for
ms-marco-MiniLM-L-6-v2. Both ran on CPU with four Torch threads.
The benchmark uses `scripts/benchmark_cpu_retrieval.py` with local
snapshot paths, a provenance source map, and a new output path outside
the repository. Add `--questions` for the natural question comparison.
Raw results are in `%LOCALAPPDATA%/TenderAI-v5/cpu-retrieval-benchmark-22.json`
and `cpu-retrieval-questions.json`. Initial dependency imports failed
because the isolated install lacked cloudpickle, narwhals and Pillow.
Those dependencies were installed in the isolated target directory.
The CrossEncoder initialization was corrected for the installed API.
No model weights, PDFs or raw queries were committed.
