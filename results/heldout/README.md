# Held-out test on unused EU tenders (23 December 2026)

**What.** A test of the TenderAI answer and extraction methods on ten EU tender documents that the project had not used before: 36 questions (29 with an answer in the document, 7 without) and 36 extraction clauses.

**How selected.** Twelve PDFs were downloaded from the EU funding and tenders portal. Each was checked against the documents already used (file hash, procedure number and repository text). Two were rejected: one draft with reviewer notes and one 5-page invitation letter. See `manifest.json`.

**Locked before the model ran.** The questions, reference answers, clause labels and scoring rules were fixed before the model ran. The rules are in `SCORING.md`, a translation of the Turkish original.

**Before and after.**
- `before` is the app result for the first run. This is the independent result: 16 of 29 answerable questions fully correct, 1 wrong, 0 invented.
- `after` repeats the same questions after a fallback search that was designed from their errors. It is not independent: 19 of 29 fully correct.
- The fallback adds a longer quotation only when the first pass finds no answer. It answered 3 more questions. The 34 answers given before did not change, and 20 probe questions on topics absent from the documents were all refused.

**Limits.**
- Small sample: the 95% Wilson interval for the first result is 37.5% to 71.6%.
- Questions, labels and grades were made by an AI assistant. The team checked them and changed no grade.
- All documents are English texts of EU bodies. The effect on other tenders is not measured.
- Clause scores use the same metric code as the development tests (`finetune/metrics.py`).

**Files.**
- `questions.jsonl`, `items.jsonl`: the test inputs, byte-identical to the locked set.
- `question_results.jsonl`: one line per question, with before and after results.
- `probes.jsonl`: the 20 probe questions with their fallback margins.
- `item_results.jsonl`: the 36 clause outputs for the base, fine-tuned and two-step models.
- `manifest.json`: the 12 downloaded documents, with source URL, hash and status.
- `summary.json`: counts and metrics, recomputed from the files above.
- `SCORING.md`: the scoring rules.

**Not included.** No PDFs are included. Obtain them from the source URLs in `manifest.json` and check their hashes.
