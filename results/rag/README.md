# RAG experiment results — Kaggle run (2026-12-10)

Produced by `scripts/kaggle_rag_experiments.ipynb` on Kaggle (Tesla T4): the 9 source PDFs were downloaded and hash-checked, the database and both chunk indexes were built, then `scripts/run_rag_experiments.py --generate` ran. Numbers: `summary.md`; per-question ranks: `retrieval_per_case.jsonl`; raw answers: `generation_predictions.jsonl`.

**Status: preliminary.** Retrieval is scored on 10 questions that have page evidence and generation on 11, so one question moves a rate by 0.10. None of the 21 evaluation cases is human-verified yet.

## Retrieval (page level, n=10)

| Config | Recall@1 | Recall@3 | Recall@5 | MRR@5 | s/query |
|---|---:|---:|---:|---:|---:|
| Dense, fixed chunks | 0.10 | 0.70 | 0.70 | 0.383 | 0.050 |
| Dense, section chunks | 0.15 | 0.55 | 0.55 | 0.400 | 0.026 |
| Hybrid (BM25 + RRF), fixed | 0.60 | 0.85 | 0.85 | 0.717 | 0.141 |
| Hybrid + parent page, fixed | 0.60 | 0.85 | 0.85 | 0.717 | 0.145 |
| Hybrid + parent page + rerank, fixed | 0.35 | 0.65 | 0.75 | 0.542 | 0.521 |
| Hybrid + parent page + rerank, section | 0.45 | 0.65 | 0.85 | 0.628 | 0.283 |

Findings:

1. **Hybrid search is the clear gain.** Recall@1 0.10 → 0.60, MRR@5 0.383 → 0.717. Tender questions name exact terms (amounts, "ISO 27001", reference numbers) that BM25 matches and the MiniLM embedding misses.
2. **Parent-page context does not change the ranking**, as expected: it only changes what the model reads. Its effect on answers was not measured separately.
3. **Reranking with the general `ms-marco-MiniLM-L-6-v2` cross-encoder made ranking worse** (MRR@5 0.717 → 0.542). In D02 and M04 it moved EuroHPC_admin p17 (the turnover table) out of the top 3 and put p49 first: a blank commitment-letter template that mentions "financial and economic capacity" and "minimum levels". The model was trained on web search questions and prefers prose that talks about the topic over a table that states the number.
4. **Chunking:** with dense search alone, section chunks rank the first page slightly better (MRR@5 0.383 → 0.400) but miss more by rank 3. In the full pipeline, section chunks are better (MRR@5 0.542 → 0.628). Neither result is decisive at n=10.
5. D03 (EuroHPC_admin p18, technical capacity) is not in the top 3 for any configuration.

Recommendation, pending team review: use hybrid + parent page with fixed chunks as the default and keep the reranker optional until a domain-suited reranker is tried.

## Generation: baseline vs advanced prompt (n=11)

The generation step used the full pipeline (hybrid + parent page + rerank, top pages), so the retrieval failures above reach the answers.
The baseline prompt intentionally omits the untrusted-document instruction included in the advanced prompt, as part of the prompt comparison.

| Prompt | Point coverage* | Cites gold page | Unsupported citation | "Insufficient" handled | JSON valid |
|---|---:|---:|---:|---:|---:|
| Baseline | 0.367 | 0.100 | 0.091 | 0.727 | 0.000 |
| Advanced | 0.233 | 0.500 | 0.091 | 0.909 | 0.909 |

\* token-overlap heuristic, read the answers before quoting it.

This table is from `scripts/rescore_rag_generation.py` (strict citations, see below). The original lenient table in `summary.md` differs in one cell: the advanced unsupported-citation rate was 0.000.

Read by hand:

- The advanced prompt cites the gold page five times as often and handles missing evidence better. Its answers are much shorter, which is why the overlap heuristic gives it less "coverage".
- **D02 shows the scope-confusion risk.** The turnover page of EuroHPC was not retrieved (reranking), and both prompts answered "EUR 8,750,000", the turnover threshold of a different tender (EUSPA). The citations point at retrieved pages, so the citation check cannot catch it. The question names the tender; a future check should reject evidence from other procedures.
- For the M questions (company profile vs criterion) the advanced answer is a bare `false`: the prompt forbids an eligibility claim and the model gave one anyway, without explanation. Eligibility stays with the decision engine.
- D03 baseline attributes EUSPA's "exactly 2 software development projects" requirement to EuroHPC: another scope error after a retrieval miss.

## Scoring changes after the run (both documented, both stricter)

- **Citation parsing.** The advanced prompt's model wrote citations as `{"id": "EuroHPC_admin_page_17", ...}`; the parser only read `document`, so the document was lost and the citation was matched on its page number alone. The parser now reads `id` and strips a trailing page suffix, and a citation must name the document to count as supported or as the gold page. `generation_rescored.json` holds both the original and the strict scores per answer.
- **Evaluation quotes.** `validate_eval.txt` (from the run) reports D05 and X01 as "quote not found on EUSPA_OP_04_25 page 41". The quote was checked against the run's page export, where the PDF table cell leaves a space before a comma ("role ,"); quote matching now ignores spaces before punctuation. That page export is outside the repository, so the check cannot be reproduced from committed files; `validate_eval.py` reports quotes unchecked until PDFs are present.
