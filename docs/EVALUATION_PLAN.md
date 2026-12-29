# Evaluation plan

The university brief requires at least 20 representative questions/test cases, varying difficulty and including multi-source questions where relevant. A draft set of 30 cases (21 from 2026-12-08, 9 document questions added 2026-12-10) now exists in [data/eval/eval_cases.jsonl](../data/eval/eval_cases.jsonl) with a validator (`scripts/validate_eval.py`); all 30 cases were human-verified on 2026-12-13 (see `data/reviews/2026-12-13_review.csv`). The 22 evidence quotes were checked against page text exported outside the repository during the Kaggle run, but that export is not committed and the check cannot be reproduced from committed files; `validate_eval.py` reports the quotes unchecked until the PDFs are present (see [data/eval/README.md](../data/eval/README.md)). Build a versioned set with question, procedure/lot, relevant source document and page, expected answer or rule result, evidence provenance, difficulty, reviewer and split. Include insufficient-evidence, alternatives, conflicting sources and cross-tender cases. Do not mix procedure revisions or near-duplicate clauses across train and held-out sets.

| Experiment | Comparison | Evidence and possible metrics |
|---|---|---|
| Chunking | fixed vs paragraph/section | Same held-out questions, chunk parameters, Recall@k or MRR and context examples. |
| Retrieval/reranking | pre- vs post-cross-encoder | Candidate lists, scores, Recall@k/MRR and both successes and regressions. |
| Advanced RAG | dense vs hybrid; parent off vs on | Identical corpus/queries and toggles; evaluate at least one technique against a baseline, ideally both. |
| Prompt | baseline vs advanced | Identical inputs/settings; JSON validity, correctness, grounding and representative outputs. |
| Fine-tuning | base vs adapted generative model | Same untouched procedure-held-out set; field accuracy/F1 and JSON validity, plus training setup and loss. |
| End-to-end | integrated user journey | Correctness, source/page citation accuracy, groundedness, usefulness, latency and explicit unknown cases. |

Select suitable metrics rather than claiming all metrics are mandatory. For each experiment retain dataset/version and split, model revision, configuration, commands, raw outputs, quantitative results when feasible, successful and unsuccessful examples, limitations and reviewer. A single smoke query or green unit tests are not a completed evaluation. Tasks `EVAL-001`–`EVAL-004`, `VAL-PHASE-07` and `VAL-FINAL` track implementation and independent validation.
