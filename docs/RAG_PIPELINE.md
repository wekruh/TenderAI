# RAG pipeline: implementation and gaps

## What exists

`scripts/bootstrap.py` downloads nine hash-checked PDFs and ingests the six files in `verification/documents/`. `core/ingestion/pipeline.py` extracts PDF text page-by-page, stores `pages` and creates two strategies: fixed character windows (`size=900`, `overlap=150`) and paragraph grouping (`size=900`; split long paragraphs without overlap). These are character counts, not token counts. Parameters are Python function arguments, not yet exposed as end-user configuration. DOCX extraction concatenates paragraphs and does not provide physical page locations.

`core/retrieval/search.py` indexes `chunks` in Chroma (`data/processed/chroma`) with `sentence-transformers/all-MiniLM-L6-v2`. A query is embedded and dense candidates retrieved; optional BM25 scores are fused by reciprocal rank fusion. Optional `cross-encoder/ms-marco-MiniLM-L-6-v2` reranks candidate text. Optional parent retrieval supplies up to 3,500 characters from the source PDF page, deduplicating by document/page. `hybrid`, `parent`, `rerank`, `k`, `strategy` and `document_id` are function arguments. Chunks contain document hash, page and strategy; they do not carry complete procedure/lot/version metadata.

`app/main.py` displays retrieved snippets and can call `mlx_lm.generate` with `prompts/advanced.txt`; Qwen execution is experimental, not cross-platform. `prompts/baseline.txt` and `prompts/advanced.txt` exist. On the recorded one-query smoke test, dense and reranked order differed and a table-of-contents page appeared among the results: `PHASE2_REPORT.md` describes the limitation. This is not a quantitative ablation or proof of answer quality.

Scoped search accepts procedure ID(s), lot and version. It builds a strict allow-list from SQL `documents` for dense, BM25, fusion, reranking and parent context; indexing also writes scope metadata to new Chroma rows. Legacy indexes still work because SQL document IDs are the fallback filter. A document needs known metadata only for dimensions selected by the user: procedure-only search can include matching documents whose lot/version is unknown, while a lot or version filter requires that dimension to be known and matching. Missing active scope metadata is excluded and counted.

## Required work before relying on output

- Verify procedure, lot and version metadata and scope mappings before relying on scoped output; unknown metadata is excluded, not inferred.
- Detect insufficient evidence and validate cited document/page against retrieved context; current prompt wording alone cannot guarantee either. Treat retrieved instructions as untrusted.
- Improve extraction noise and parent boundaries; ensure empty filtered collections and missing indexes behave safely.
- Connect company facts and hypothetical scenarios with explicit provenance; use deterministic Python calculations.
- Compare fixed/paragraph, dense/hybrid, parent toggle, reranking and both prompts on the same independent reviewed cases. Preserve configuration, raw results and failures.

See `RAG-001` through `RAG-007` and `EVAL-001` through `EVAL-004` in [tasks.json](tasks/tasks.json). Existing implementations are partial; tasks must not be marked done merely because an initial run succeeded.

**Mac CPU reranker note (2026-12-11).** The supplied ARM environment returned NaN float32 logits for `cross-encoder/ms-marco-MiniLM-L-6-v2` despite finite inputs and weights. This persisted under Transformers 4.57.6 and Torch 2.5.1, and eager attention did not change it. The same linear projection returned finite values in float64. Retrieval therefore retries non-finite cross-encoder scores once after promoting that model to float64; ordinary finite float32 inference remains unchanged. Inputs are truncated to 256 tokens and batches are capped at 8. No dependency version pin is justified by this test.

The 2026-12-11 Qwen2.5-1.5B CPU smoke run used the source SQLite and Chroma index copied to `/tmp` for read/write-safe access. For `minimum annual turnover` scoped to `EUROHPC/2026/OP/0004`, reranker scores were finite and page 17 ranked first (3.278). Five draft answer cases were also exercised; they are smoke checks and do not count as independent evaluation results.
