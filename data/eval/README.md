# Evaluation cases (EVAL-001)

`eval_cases.jsonl` holds the evaluation questions required by the brief (at least 20, varied difficulty, multi-source where relevant). One JSON object per line. Validate with:

```bash
python scripts/validate_eval.py          # checks quotes against local PDFs when bootstrap has downloaded them
python scripts/validate_eval.py --strict # also fails until 20 cases are human-verified
```

**Review status:** The 30 cases were human-verified on 2026-12-13. See `data/reviews/2026-12-13_review.csv` for recorded decisions. Review applies to the current case set and does not validate model outputs.

The validator accepts `human_verified` only when `reviewer` is listed in [`reviewers.json`](reviewers.json), `reviewed_at` is a non-empty ISO date, and the reviewer differs from `drafted_by` when present. Names are matched after trimming and without case sensitivity. The checked-in allowlist contains the named team reviewer. Add further real reviewers through the team review process. An additional whole-word blocklist rejects obvious AI names even if they are listed.

## Fields

| Field | Meaning |
|---|---|
| `id` | `S` structured/API, `D` single document, `X` cross-document, `M` document + company database, `I` insufficient evidence, `SC` scope/leakage |
| `category`, `difficulty` | see `CATEGORIES`/`DIFFICULTIES` in `core/evaluation/cases.py` |
| `sources` | which of `document`, `database`, `api` the answer needs |
| `procedure_refs` | tender references the answer must stay within |
| `expected_answer`, `answer_points` | reference answer and the key facts a grader checks (correctness/completeness) |
| `evidence` | `{document, page, quote}`; `document` is the PDF file stem from `docs/SOURCE_DOCUMENTS.json`; the quote must occur on that page (used for Recall@k/MRR and citation accuracy) |
| `check` | recomputable expected value: `count`/`list`/`argmax`/`shared_procedure` over the TED snapshot `data/samples/ted_notices.json`, or `rule` (company facts vs requirement through the deterministic decision engine) |
| `review` | `status` (`draft`, `human_verified`, `rejected`), `drafted_by`, `reviewer`, `reviewed_at`, `notes` |

Structured (`S`) answers refer to the checked-in 300-notice TED snapshot, which samples 25 notices per selected month; they are not market statistics and will change if the snapshot is replaced.

## Historical gaps (2026-12-08)

- Only 11 cases have PDF evidence, all from five previously extracted requirements (EUSPA, EuroHPC admin, Eurofound). RAG/chunking ablations need more document questions across the other PDFs, including paragraph-spanning answers, tables, the Turkish ITO document and document-only insufficient-evidence questions. These will be added once the PDFs are available to the drafter.
- `D01`, `D02`, `D04` and `D05` reuse sentences that also appear in `verification_phase2/training/*.jsonl`. That is acceptable for RAG evaluation but **not** for fine-tuning evaluation, which needs a procedure-held-out set (DATA-003/FT-003).
- `SC01` still needs a page-1 quote naming the EUSPA/OP/04/25 subject.

## İnceleme adımları (reviewer checklist)

1. Open the PDF at the given page and confirm the quote and that `expected_answer` follows from it; for `S`/`M` cases confirm the question is meaningful (the validator already recomputes the value).
2. Fix the question or answer if needed; reject cases that are ambiguous.
3. Add the real team reviewer name to `reviewers.json`, then set `review.status` to `human_verified` (or `rejected`), your name in `reviewer`, and the date in `reviewed_at`. AI assistants may not be reviewers.
4. Run `python scripts/validate_eval.py` and open a PR. The two teammates should not verify only their own drafted cases.
