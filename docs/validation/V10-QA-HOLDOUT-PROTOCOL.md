# V10 real QA holdout protocol

The local holdout contains 30 English questions, ten from each of
BUDG/2026/OP/0013, EC/2024/OP/0024 and EFSA/2025/OP/0001. These procedures
and source hashes are excluded from training and from the previous 110-question
evaluation. The training manifest must also pass the disjointness check before
inference. Questions and private reference answers are stored separately outside
Git. The references record the original PDF SHA-256, physical page and exact
source quotation. They are machine-prepared source checks and have no human
approval status.

## Frozen inputs

The question manifest SHA-256 is
`b04b8e94084d10747cd39b60274faa7dccfe84f7fee932e31442feff12ad5e25`.
The private reference manifest SHA-256 is
`20b647c88f2e0ccaed8dadbe10b8b1ba4136d223d296ee23c0383e61118eefeb`.
The source PDFs and links are listed in [SOURCE_DOCUMENTS](../SOURCE_DOCUMENTS.json).
The [Commission legal notice](https://commission.europa.eu/legal-notice_en)
and [EFSA legal notice](https://www.efsa.europa.eu/en/legalnotice) describe
reuse with attribution subject to individual notices and third-party rights.
Only local source text is retained for this experiment.

## Comparison

Use the same scoped hybrid retrieval, parent context, focus, five hits and
reranker off for each variant. C+ runs the existing combined base path. V10
uses the tuned direct draft and the separate verification call. A base-direct
control on the new 30 separates the effect of the adapter from the change in
answering method. The previous 110 are regression cases with cached C+ outputs
and retrieval order checked. Legacy cached outputs lacking document IDs can only
be checked for page order and source-scoped retrieval. No reference answer or
reference page is passed to retrieval or generation.

Source-grade all variants after output hashes are frozen. Record complete,
partial, wrong and abstained outcomes under strict full-reference coverage and
question scope. Physical-page Hit@5 requires the matching source hash and page.
The agreed strict gates are at least 23 complete, at most one wrong, at most four
abstentions, at least 29 page hits and at least three more complete answers than
C+. These gates do not replace independent human review or phase validation.

## Local checks

Run `python -m unittest discover -s tests -p test_qa_v10_evaluation.py -v`.
Run `python scripts/validate_v10_qa_holdout.py --questions PATH --references PATH
--exclude-questions PREVIOUS_MANIFEST` for each previous or training provenance
manifest. Each exclusion row needs `procedure` and `sha256` fields. The script
checks file hashes, exact quotations, physical pages and split isolation.
Inference requires the separately authorized local model and isolated index.
