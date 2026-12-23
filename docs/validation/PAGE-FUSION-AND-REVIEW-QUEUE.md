# Page fusion and review queue audit

## Retrieval comparison

The CPU experiment compares chunk-level hybrid RRF with a frozen variant
that ranks each page by its best lexical and dense chunk, then fuses the page
rankings. Both use 160-word chunks with 30-word overlap, the same MiniLM
snapshot and procedure scope. The 19 existing natural questions provide
development evidence only. Gold pages are used solely for scoring.

| Method | Hit@1 | Hit@5 | MRR@5 | Mean query time |
|---|---:|---:|---:|---:|
| Chunk hybrid | 11/19 | 14/19 | 0.6263 | 6.6 ms |
| Page fusion | 11/19 | 14/19 | 0.6263 | 9.0 ms |

Page fusion recovered D06 at rank five and lost D07, previously rank five.
D03, D10, D12 and X02 missed in both. Their questions involve a broad
project reference, hosting language, a named criterion and a comparison
across procedures respectively. D06 and D07 have nearby financial clauses
with different conditions. These are plausible sources of ambiguity, and
the experiment does not isolate their causes. The method offers no aggregate
gain on this sample. Application defaults remain unchanged.

Run `python -m scripts.compare_page_fusion --encoder <local-snapshot> --out
<new-external-json>` with the cached MiniLM revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, local source PDFs and the
retrieval dependencies. Raw results remain in
`%LOCALAPPDATA%/TenderAI-v5/page-fusion-frozen.json`.

## PDF review queue

`python -m scripts.audit_review_queue --drafts <draft-jsonl> --sources
<source-manifest-jsonl> --out <new-external-jsonl> --limit 24` checks source
inventory, PDF hash, page text, schema and unreviewed state. Text matching
ignores punctuation and whitespace and cannot establish semantic correctness.
Selection prioritizes explicit expressions, then type and procedure diversity.
The run checked 95/95 mechanically and produced 24 candidates across 16
procedures. Eleven have expressions and thirteen remain null. The UI loaded
all 24. The local queue is
`%LOCALAPPDATA%/TenderAI-v6-sources/review-queue-audited-v2-24.jsonl`.
Its SHA-256 is
`85b0ffc77d2abd942ed030be364c5486d7bcbe17ff0e3cf182976dba8b99e392`.

Source rights remain unknown. Even the explicit suggestions need a reviewer
to check scope, thresholds, alternatives, consortium rules and surrounding
text. No queue record is approved for training. None of its procedure IDs
overlap the existing real fine-tuning files. Tentative split fields are
incomplete or conflicting in 20/24 rows, so they cannot establish a valid
split. Group and rights decisions remain open.

## UK source verification

The [OCP registry](https://data.open-contracting.org/en/publication/41)
identifies the Find a Tender publisher license as OGL v3.0 and requires
attribution. Third-party rights still require review. The independent
`python -m scripts.verify_uk_archive --candidates <batch-jsonl> --fetch`
streamed the public 2024 archive and matched 150/150 raw record hashes,
release identifiers, dates, JSON pointers, normalized text and candidate
IDs. The batch SHA-256 is
`724879442eabfb1eacdfaba1ece3438eeaafca09aa301102bd07e5d5f42da9be`.
This verifies provenance only. UK records lack PDF pages and are not accepted
by the PDF review UI. They remain unreviewed and excluded from training.

Two independent AI suggestions were compared for 20 sampled records from
the batch. Four had identical non-null proposals, twelve both abstained and
four had a proposal from only one pass. Matching proposals still omit
qualifiers such as jurisdiction, evidence stage or project similarity.
Agreement cannot establish a correct label. No record was approved.
