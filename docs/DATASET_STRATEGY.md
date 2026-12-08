# Dataset strategy

## Sources and labels

`data/samples/ted_notices.json` contains 300 real TED notices selected from 12 year/month windows in 2024–2026. Each window contains the most recent 25 in that month, so it is not representative; form types include competition and result notices. Publication IDs are not necessarily unique procedures or lots. Preserve raw provenance, distinguish amendments and link to documents only when supported by evidence.

`docs/SOURCE_DOCUMENTS.json` lists official download URLs and SHA-256 values; `scripts/bootstrap.py` verifies them before use. Source PDFs, model artifacts and local SQLite/Chroma files are excluded from Git. `verification_phase2/REQUIREMENTS_DATASET.json` contains five partial manual examples; `data/annotations/review_queue.csv` is locally generated and contains unreviewed candidates, not ground truth. Counts can change with extraction dependencies. A user must verify original text, target, mandatory status, scope, alternatives, page and applicable amendments before accepting a record.

## Team exchange and splits

Reviewers use the Streamlit review screen and their own names. Export JSONL/CSV and transfer it securely to a trusted teammate; import compares candidate ID, file, page and original text and does not overwrite differing existing decisions. Identity is not cryptographically verified, and there is no real-time synchronization. Agree on who reviews each subset and resolve conflicts manually.

Separate real from synthetic records. Group train/validation/test by procedure, including all lots and revisions; detect duplicate or near-duplicate clauses across groups and reserve the test split until final evaluation. `scripts/export_training.py` requires approved, procedure-linked records and at least three groups; it is not proof that annotations are accurate or the data is sufficient. The 100 reviewed requirements and 10 verified matches are development targets, not academic mandates. See [DATA_ACCESS.md](DATA_ACCESS.md) for reproduction and access limitations.
