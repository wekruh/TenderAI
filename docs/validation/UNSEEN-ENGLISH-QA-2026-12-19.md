# Held-out English QA rehearsal

One monitored run used 20 newly written English questions over the same five
local source PDFs as the earlier rehearsal. The source and novelty audit was
completed before inference. The questions were held out from the prior ten,
though they share procedures and documents with that rehearsal. Reference
answers were not supplied to retrieval or generation.

The run used the unchanged V5 NF4 adapter, pinned sharded base, MiniLM CPU
embeddings, procedure-scoped hybrid search, parent context and focus enabled,
k=5 and reranking disabled. The harness reused the prior index in an isolated
copy. Code hashes were identical before and after. All 64 base files matched
the reshard manifest and all question source hashes matched. The original
index was unchanged. The copied Chroma database changed its write-lock
bookkeeping on opening, while collections, segments, embeddings, metadata,
full-text content, queue and vector files matched the original.

## Results

The process exited successfully. Both source graders agreed on the following
counts.

| Outcome | Count |
|---|---:|
| Complete | 9 |
| Partial | 1 |
| Wrong | 1 |
| Abstained | 9 |

The expected source page appeared in the top five for 20 of 20 questions.
This does not establish answer correctness. Fresh-11 omitted the end of the
referenced annex requirement. Fresh-16 selected a financial formula instead
of the requested technical threshold. Review the source before using any
answer. These results show substantial remaining generation and selection
limitations on new questions.

## Evidence and limits

The frozen question manifest SHA-256 is
`be10e57c566c21b2ae00992fd5cab08f0dc897ed3860fe8ef6cb4d80a8a4a300`.
The result SHA-256 is
`eb7486e4fb3df96b9b19f56f7fd24db566cd9f29139128a97fedc581bd1cb143`.
Local evidence is in `%LOCALAPPDATA%/TenderAI-unseen20-rehearsal` with
`qa-unseen20-results.json`, `monitor.jsonl`, `preflight-hashes.json` and
before/after code hashes. The monitor sampled at most 70.4% RAM, 38°C GPU and
3,759 MiB VRAM, with at least 98,348,711,936 bytes free on disk. No model
training or settings changes were made for this run. The small shared-source
set does not establish accuracy across unseen procedures or independent
human approval.
