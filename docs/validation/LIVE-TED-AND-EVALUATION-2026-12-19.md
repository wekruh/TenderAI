# Live TED and evaluation evidence check

## Live API flow

On 19 December, the application client queried the public TED search endpoint
for CPV 72000000, 1–30 November 2026, limit 5. The request returned 5
notices out of 4,977 matches. The first source link was
https://ted.europa.eu/en/notice/-/detail/829393-2026 .
Using the real database schema in an isolated temporary SQLite file, `store`
inserted 5 notices. Repeating the operation updated 5 and inserted 0.
The persisted count remained 5. The application displays normalized notices
and their source links via `summarize` in `app/ted_panel.py`.
No production database or private data was modified. Live counts can change.

## Evaluation evidence

- [Integrated evidence](EVAL-004-evidence.md) records 30 reviewed cases and
  22 source quotes checked. The case validator verifies references and rules,
  while generated-answer correctness still needs independent human review.
- [Run 2 retrieval comparison](../../results/run2/rag/summary.md) and
  [rescored generation](../../results/run2/rag/generation_rescored.json)
  document retrieval and prompt comparisons. [Local prompt smoke](PROMPT-local.md)
  provides additional real-model evidence.
- [Fine-tuning comparison](../../results/run2/finetune/comparison.md)
  documents the earlier held-out comparison. Later V5 results are in
  [the Windows evaluation](V5-WINDOWS-EVALUATION-2026-12-17.md).
- [Browser flow](BROWSER-FLOW-CHECK.md) demonstrates the integrated workflow
  on two PDFs. The separate [CPU retrieval experiment](CPU-RAG-RETRIEVAL.md)
  reports reranking and natural-question results, including failures.

Run 2 compares dense fixed and section chunks, hybrid retrieval and parent
context, and reranking on the same 19 retrieval questions. Reranking reduced
MRR@5 from 0.526 to 0.461 in the fixed-chunk parent configuration. The
baseline and advanced prompt comparisons use 20 generation questions per
configuration. The reported answer coverage is a token-overlap heuristic.
The historical summary reports zero human-verified cases at that time.
Later case validation and review records must be considered separately.

## Remaining limitations

The live API check exercises search and persistence, without asserting
complete procurement eligibility. Retrieval and citation checks establish
source matching, while answer entailment and usefulness require review.
Existing development excerpts have been inspected repeatedly, so their
scores cannot establish independent generalization. The pending independent
final validation and human review remain open.
