# Submission readiness review, 19 December 2026

This is a technical evidence inventory, not a grade or independent human approval.
The brief lists 90 points in its grading table on page 1. It does not allocate
the remaining 10. Submission is 27 December. Live demonstrations are
29-30 December, 12:00-19:00, 20 minutes per group. No slides are required.

| Requirement | Brief pages | Evidence and status | Remaining verification |
|---|---|---|---|
| REQ-VALUE-001 | 2, 12 | Implemented. Company scenarios and source inspection provide domain value. | Review usefulness against real decisions. |
| REQ-DATA-001 | 3 | Implemented. Nine public PDFs, 721 extracted pages, source metadata and chunking. | Some procedure, lot and version mappings unknown. |
| REQ-DB-001 | 3-4 | Implemented. SQLite records and Chroma vectors, used in workflow. | Verify clean bootstrap and representative records. |
| REQ-API-001 | 4 | Verified isolated live TED query returned five notices, inserted five, then updated five without duplicates. | Repeat live query and saved-record retrieval on submission host. |
| REQ-GEN-001 | 4, 7 | Implemented. Qwen cited answer and extraction in browser flow. | Citation matching does not establish semantic completeness. |
| REQ-EMBED-001 | 4-5 | Implemented. MiniLM embedding and vector search in browser and CPU benchmark. | Explain English text choice and record model revisions. |
| REQ-CHUNK-001 | 5 | Compared fixed and section chunks on 19 questions in Run 2. | Explain configurations and measured trade-offs. |
| REQ-RERANK-001 | 5-6 | Implemented and compared cross-encoder, reduced retrieval quality in tested configuration. | Show before/after, enable actual stage for demonstration. |
| REQ-RAG-001 | 6-7 | Hybrid and parent context implemented; Run 2 compares against dense baseline. | Explain why selected techniques help and limitations. |
| REQ-PROMPT-001 | 7 | Baseline and advanced prompts compared on 20 questions; Run 2 citation metrics. | Review semantic completeness and failures. |
| REQ-FT-001 | 7-8 | Actual QLoRA V5, base versus tuned, checkpoints and application loader tested. | Same 22 inspected development excerpts are not independent held-out evidence; qualify results and retain historical held-out protocol. |
| REQ-EVAL-001 | 9-10 | 30 reviewed cases and 19 retrieval questions; quantitative comparisons and failures recorded. | Independent end-to-end semantic evaluation and new candidate labels pending. |
| REQ-UI-001 | 8 | Real Chrome run exercised upload, indexing, cited QA, F extraction and hypothetical Growth. | Full human rehearsal with different documents; reranker off in latest smoke. |
| REQ-SUBMISSION-001 | 1 | Code, README, six-page report draft, results, local model artifacts and demo guide. | Verify clean install, artifact delivery and final report approval. |

## Grading categories

Multi-source integration 10, chunking/embeddings/retrieval 15, advanced
RAG/reranking 20, prompt engineering 10, generative fine-tuning 20,
evaluation 10, usability/live demonstration 5. Total listed 90.

## Evidence

See [live TED and evaluation](LIVE-TED-AND-EVALUATION-2026-12-19.md),
[browser flow](BROWSER-FLOW-CHECK.md), [CPU retrieval](CPU-RAG-RETRIEVAL.md),
[V5 training](V5-WINDOWS-TRAINING-2026-12-17.md),
[V5 experiments](V5-FGH-EXPERIMENTS.md),
[V9 pilot](V9-RESUMED-PILOT-2026-12-19.md). The report is submitted separately and is not in the repository. The original assignment PDF
is local and is not redistributed.

## Decision

Implementation evidence is substantial. Final submission remains pending
independent phase validation, review of source mappings and semantic errors,
and human approval under the project workflow. No grade is predicted.
