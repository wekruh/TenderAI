# Current project status

This document reports observed prototype capabilities, not completion of the university assignment. The [task manifest](tasks/tasks.json) records the initial development plan and dependency/status snapshot. The GitHub issue tracker was retired on 2026-12-27 for academic submission. Phase and final validations remain open in the recorded validation process.

| Area | Implementation and evidence | What remains |
|---|---|---|
| TED | 300 real notices from 12 year/month windows are available as `data/samples/ted_notices.json`; competition and result types are included. `scripts/collect_ted.py` can query TED. | Sample is biased toward the last 25 notices of each selected month; robust corrections, lot and full live application integration need work. |
| Sources and labels | Bootstrap obtains and ingests nine official PDFs with recorded hashes (six until 2026-12-12; BUDG, EC and EFSA were added so all evaluation questions are retrievable); eight are linked to their procedure, ITO_RPA has no procedure reference. Five partial source-backed requirements and roughly 1,434 unreviewed candidates exist; counts vary with extraction versions. | Verify notice/procedure/lot/version relationships and review individual requirements. Neither 100 labels nor 10 matches is a university-mandated minimum. |
| Local app and database | SQLite storage, review queue/history, profile/scenario JSON, notices and experimental search UI exist. The first sidebar page, “Akış”, connects profile create/edit, searchable/paginated procedure selection (documented/requirement-bearing procedures first, then TED procedures), examined requirement decisions, single/all-procedure scenario comparisons and procedure-scoped grounded search. Database schema initialization and seed data run once per Streamlit process, using a 30-second SQLite connection timeout. Existing module pages remain available. | A single automated real-model browser walkthrough passed on 2026-12-16 ([local demo](validation/UI-002-local-demo.md)); shared database, authenticated reviewer identity and independent human demo review remain unverified. Akış reports only locally stored examined requirements; model-backed answers still require local model dependencies and artifacts. Manual review exchange is not live sync. |
| RAG | Fixed and paragraph chunking, real embeddings, Chroma, BM25/RRF, parent page context, cross-encoder and experimental MLX Qwen output have been exercised on real data. Procedure/lot/version scope filtering uses SQL document metadata and requires known values only for dimensions selected by the user; unknown active dimensions are excluded and counted. On 2026-12-11, the Mac CPU cross-encoder produced finite scores after a float64 retry and ranked EuroHPC admin page 17 first for “minimum annual turnover”. | Scope mappings still need verification; answer support is a conservative anchor check, not semantic entailment; citation and insufficient-evidence behavior need independent evaluation. See [RAG_PIPELINE.md](RAG_PIPELINE.md). |
| Decision engine | Four outcomes, nested boolean expressions, numeric/unit/currency and date/scope checks, with unit tests. CORE-002 adds deterministic baseline, single-investment and combined-investment comparisons, deduplicated by procedure + lot, with requirement provenance, list-valued fact unions, scalar-conflict reporting, hypothetical fact labels, not-applicable-aware counts and unknown-safe deltas. | Comparison is limited to locally stored requirement rows and is not independently validated; it does not establish complete eligibility or predict winning. The local virtual environment passed 125 unit tests on 2026-12-16. Evidence fields do not verify underlying evidence. |
| Fine-tuning | Run 2 on Kaggle T4 (2026-12-12, QLoRA v2, Qwen2.5-1.5B; `results/run2/`): on 22 real human-verified excerpts, base → 6-shot → fine-tuned v2 gives schema validity 0.14 → 0.18 → 0.82, core condition F1 0.00 → 0.29 → 0.55, exact match 0.00 → 0.00 → 0.18; leakage check 0 train/test pairs. Run 1 (`results/finetune/`) kept for reference. | 22 real labels human-verified on 2026-12-13 (PR #59), still a small set; v2 synthetic scores (exact 0.75) are tuned-on-test; hand-read errors: alternatives dropped (`euspa_t5`), invented conditions (`budg_ffc`, `ec_patch`), off-schema qualifiers; validation loss rises slightly after step 60; no real Turkish excerpt yet; the v2 adapter was loaded through the app model loader on CPU on 2026-12-16, with one identical-input base/adapter smoke comparison. See [FT-003 local smoke](validation/FT-003-local-smoke.md). |
| Fine-tuning smoke test | Real 10-step Qwen 1.5B MLX LoRA smoke test and adapter were produced locally. | Only a few examples; not the final training/evaluation. Windows CUDA execution remains unverified; the separate v2 PEFT adapter passed a local CPU loader/extractor smoke test. |
| Evaluation set | 30 human-verified cases (9 structured/API, 19 with PDF evidence (9 added 2026-12-10 from BUDG, EC, EACEA and EuroHPC), 4 document + company-profile, insufficient-evidence and scope cases) in `data/eval/eval_cases.jsonl`; `scripts/validate_eval.py` recomputes structured/rule answers and checks quotes on PDF pages. | All 30 cases human-verified on 2026-12-13 by Mohammed Mustafa Kareem Kareem (`data/reviews/2026-12-13_review.csv`, PR #59). `validate_eval.py` reports the 22 quotes unchecked until PDFs are present; run 2 found all 22 quotes on their PDF pages (`results/run2/validate_eval.txt`). |
| RAG experiments | Run 2 on Kaggle T4 (2026-12-12, all 9 documents, 19 retrieval questions; `results/run2/`): hybrid + parent page MRR@5 0.526 vs dense 0.355; the procedure scope filter raises it to 0.581 and cuts query time 3.5×; the general reranker lowers it to 0.461 (855 scores, none NaN); advanced prompt with scoped retrieval cites the gold page 0.47. Run 1 (`results/rag/`, 10 questions) kept for reference. | Small question set (19 retrieval, 20 generation); answer coverage is a heuristic plus manual reading; a citation-name bug hid correct answers for OP_nnnn documents (fixed in PR #57, re-scored in PR #58); default retrieval setting (reranker on/off) awaits a team decision. |
| Generation and API in the app | Cross-platform answer generation (transformers, shared model with the extractor, citation check against retrieved pages); live TED API search with save to the database. Headless Streamlit tests with a mocked generator and API. Five preliminary CPU runs of the real Qwen model were recorded on 2026-12-11; unsupported outputs are hidden and I01 is classified as insufficient. | The five cases are draft and not human-reviewed; the support heuristic does not detect incomplete answers or all semantic errors. Live TED API behavior remains unverified from a user machine. |
| Setup and tests | Repository, issues, CI and a clean GitHub clone with a new Python 3.12 environment were exercised on macOS; 20 unit tests were recorded after review exchange changes. | Windows and concurrent edits are not verified; external PDF/model downloads and disk space are required. CI success is not final validation. |

Project objective, user workflow and exclusions: [PRD.md](PRD.md). Sources and reproducibility: [DATA_ACCESS.md](DATA_ACCESS.md). Original PDF-derived mandatory requirements: [ASSIGNMENT_REQUIREMENTS.md](ASSIGNMENT_REQUIREMENTS.md). Historical research and reports are preserved; their statements describe the time of those tests, not necessarily today's state.

## Submission preparation

On 2026-12-16, strict evaluation validation found 30 human-verified cases and 22 matching PDF quotes. A live TED search returned five notices. The source-context display and prompt smoke comparison are documented in [PROMPT-local](validation/PROMPT-local.md). The six-page report is submitted separately and is not in the repository; the [readiness inventory](validation/READINESS-2026-12-16.md) awaits independent review and submission approval.

## Decision safety recheck — 2026-12-16

The regression suite passed 135 tests. The read-only local check grouped 20
stored requirement rows into 15 source groups, 5 of which have conflicting
expressions. All local rows remain machine-extracted or partially reviewed.
Unreviewed expressions no longer produce definitive satisfied counts. A
EuroHPC browser walkthrough showed 10 unknown criteria and zero newly
satisfied criteria after a hypothetical change. See
[decision safety checks](validation/DECISION-SAFETY-2026-12-16.md).
Earlier demo and report counts describe the pre-fix behavior.

A subsequent source reconciliation produced seven source-bound technical
proposals, covering the five conflict groups plus SV1 and P2. The proposals
are shown in requirement details and remain unreviewed. See
[reconciliation](validation/SOURCE-RECONCILIATION-2026-12-16.md).

## Presentation rehearsal — 2026-12-17

Local source sync added three manifest PDFs and linked EACEA after backing up
SQLite and Chroma. The local store now contains 9 documents, 721 pages and
5,366 chunks. Eight documents have procedure links. ITO_RPA remains unlinked.
The 20 requirement records and their review states were preserved.

The current regression suite passed 142 tests. Browser and retrieval checks,
model limitations and presentation steps are recorded in
[the rehearsal](validation/PRESENTATION-REHEARSAL-2026-12-17.md).
Independent validation and final submission approval remain pending.

## Grounded answer safety — 2026-12-17

A five-case local base-model check exposed bare numeric answers that could
pass the support check. The guard now rejects bare numbers and checks
currency/amount pairs against cited pages. The recorded answers were rejected
on offline replay. See [grounding check](validation/GROUNDING-CHECK-2026-12-17.md)
for scope and limitations.

## Page focused retrieval experiment — 2026-12-17

The page focused search found a gold page in 14/19 top-five lists compared
with 13/19 for the scoped baseline without reranking. The application exposes
both search options. The experimental prompt has two incomplete diagnostic
results and needs further evaluation. See the
[experiment](validation/FOCUSED-RETRIEVAL-2026-12-17.md).

## Colab QA retrieval evaluation — 2026-12-17

The separate QA adapter was tested with local retrieval on 15 public cases.
All gold pages were retrieved in 9/15 cases. Exact citation sets matched in
8/15 base and 5/15 adapter outputs. An experimental per-procedure comparison
improved X02, while X01 remains incomplete. Application defaults are unchanged.
See [the evaluation](validation/COLAB-QA-RETRIEVAL-2026-12-17.md).

## V4 extraction evaluation readiness — 2026-12-17

The archived V3 outputs were re-scored on 22 reviewed excerpts. These
inspected examples remain development data. Matched local base/V3/V4
evaluation and split screening are available, with no independent approved
real test established. The synthetic training procedure metadata is
incomplete for inherited rows. See
[V4 real extraction readiness](validation/V4-REAL-EXTRACTION-2026-12-17.md).
The full MPS development comparison completed on 22 excerpts. V3/V4
schema validity was 0.8636/0.8182, exact match 0.1818/0.2273 and core F1
0.5909/0.5778. Independent review remains pending.

## V5 extraction preparation — 2026-12-17

V5 adds a pinned 3B CUDA training workflow and a separate real development
evaluator. The local base-only MPS evaluation completed 22 excerpts. Free
Colab T4 allocation was rejected twice due to usage limits, so no V5
training or adapter evaluation completed. The optional MLX pilot remains
unverified on hardware. See [V5 evaluation and Windows instructions](validation/V5-REAL-EXTRACTION-2026-12-17.md).

## V5 Windows evaluation — 2026-12-17

The completed V5 adapter scored 100% core F1 on 46 synthetic examples
and 59.09% on 22 real development excerpts. All initial real targets
remain unmet. Application integration was deferred. A bounded English PDF
diagnostic retrieved gold pages for two of three cases. See the
[evaluation evidence](validation/V5-WINDOWS-EVALUATION-2026-12-17.md).
Independent review remains pending.

## V5 inference experiments — 2026-12-17

The Windows QLoRA run completed two epochs on 2010 synthetic examples.
See [training evidence](validation/V5-WINDOWS-TRAINING-2026-12-17.md).
Phase 1 evaluated the frozen adapter on 46 synthetic examples and 22
previously inspected real development excerpts. Core F1 was 100% and
59.09% respectively. The real excerpts are not an independent test.

Phase 2 compared five inference methods on the same development excerpts.
Schema-constrained decoding (C) reached 100% schema validity with core F1
unchanged at 59.09%. Evidence followed by extraction (E) reached 69.77%
core F1, below the 70% target, with 81.82% schema validity. These exploratory
results do not establish generalization. See the
[experiment design](validation/V5-INFERENCE-EXPERIMENTS.md).
No V6 training or application default change was made. Independent
human review and a procedure-held-out evaluation remain pending.

The Windows regression ran 273 tests, with 267 passed and 6 skipped.
`python scripts/validate_tasks.py` reported 38 tasks, 14 requirements
and zero errors. The commands were
`python -m unittest discover -s tests -v` and the task validator above.

## V6 source preparation — 2026-12-18

The audit screened 31 newly collected PDFs and nine legacy PDFs, for
40 distinct hashes. All nine legacy PDFs were excluded from tentative
partitions. The screen found 132 near-duplicate selected-page pairs.
Fifteen groups received tentative partitions, with 11 train, two validation
and two test. No procedure, hash or connected group had mixed assignments.
All 40 records remain quarantined because reuse rights are unconfirmed.
No training or human approval was performed. See
[data preparation](validation/V6-DATA-PREPARATION.md).

The final Windows regression ran 277 tests, with 271 passed and six skipped.
Task validation reported 38 tasks, 14 requirements and zero errors.

## UK source review interface — 2026-12-18

The local UK OCDS review interface loads 155 source-only, non-diagnostic
records. Archive hashes and source pointers were independently checked for
all 155. Decisions remain local and do not authorize training. See
[UK source review](UK-REVIEW-UI.md) for the launcher and limitations.
Independent proposals require human review of context, rights and scope.
The two blind passes shared at least one proposed condition in 64/155 records.
The local priority queue contains 24 records and 25 partial conditions.
Agreement cannot establish complete or correct labels.

The Turkish interface separates the English source, AI translation and model
interpretation. One-click feedback and optional corrections are stored in a
separate local table without training approval. All 24 translations matched
their source hashes. A synthetic Chromium flow verified save and navigation.

The Windows regression ran 351 tests with three skipped and zero errors
using `PYTHONUTF8=1`. Task validation reported 38 tasks, 14 requirements
and zero errors. Synthetic HTTP tests covered all four feedback states.
The background loopback launcher and stop script were also checked locally.

## V6-A training and evaluation — 2026-12-18

The V6-A synthetic training completed locally. On 22 inspected real
development excerpts, V6-A F scored 60.00% Core F1 versus 71.11% for
V5 F. The synthetic regression scored 95.08% Core F1 for both, with
lower V6 exact match. V5 F remains the stronger development candidate.
No V6-B training or application integration was performed. See
[training evidence](validation/V6-A-TRAINING.md),
[data audit](validation/V6-DATA-AND-EVALUATION.md) and
[evaluation](validation/V6-A-EVALUATION.md).

The Windows regression ran 293 tests, with 287 passed and six skipped.
Task validation reported 38 tasks, 14 requirements and zero errors.

## Local review interface — 2026-12-18

The CPU-only loopback review page was implemented and tested with temporary
fixtures. The corrected v4 queue loaded 13 unreviewed drafts, with PDF hashes
and page bounds verified. The queue remains local and reuse rights are
unknown. No human decisions or training export were created. See
[local review instructions](LOCAL-REVIEW-UI.md).

The Windows regression ran 287 tests, with 281 passed and six skipped.
Task validation reported 38 tasks, 14 requirements and zero errors.

## Final browser rehearsal — 2026-12-19

The isolated Chrome flow passed PDF upload, indexing, cited English QA, V5/F extraction and synthetic company/Growth display. See [browser rehearsal](validation/FINAL-BROWSER-REHEARSAL-2026-12-19.md). The original model shards exceeded the RAM guard on the first attempt; the verified local resharded base passed. This check does not establish semantic accuracy or full eligibility.



### Stage 1 QA diagnosis (2026-12-20)

See [Stage 1 report](validation/STAGE1-QA-DIAGNOSIS-2026-12-20.md). The 30-question development diagnostic is provisional and has no human approval. No model was trained or integrated.

Stage 2 QA development variants did not meet the acceptance gate. See [Stage 2 report](validation/STAGE2-QA-2026-12-20.md). Human review remains pending.

### Stage 3 QA diagnostics

[Direct capacity](validation/STAGE3-CAPACITY.md) used oracle evidence and
has provisional grades with ambiguities documented in
[the grading recheck](validation/STAGE3-OPTIONS.md). The
[page-level reranker test](validation/STAGE3-RANK.md) reduced Hit@1 from
27/30 to 21/30. These development results do not establish end-to-end
accuracy. No defaults changed. Human review remains pending.

Stage 4 experimental QA comparison did not meet the acceptance gate. See [STAGE4-QA](validation/STAGE4-QA.md). Scores are provisional; defaults remain unchanged.

Stage 5 format comparison is documented in [STAGE5-FORMAT](validation/STAGE5-FORMAT.md). Results are provisional and the default application is unchanged.

Stage 6 cached evidence binding did not establish a supported-answer gain. See [report](validation/STAGE6-QA.md). Human review remains pending.

Stage 7 fresh-procedure context comparison is documented in [STAGE7-QA](validation/STAGE7-QA.md). Provisional results did not improve supported accuracy. Human review remains pending.

Stage 8 layout pilot did not establish a supported-answer gain. See [report](validation/STAGE8-QA.md).

Stage 9 structured table pilot: see [STAGE9-QA](validation/STAGE9-QA.md). Limited coverage; human review pending. Application defaults unchanged.


Stage 10 hybrid pilot results and limitations are recorded in [STAGE10-QA.md](validation/STAGE10-QA.md). Default behavior remains unchanged.

Stage 11 parser comparison is recorded in [STAGE11-PARSERS.md](validation/STAGE11-PARSERS.md). Existing defaults remain unchanged.

## Stage 12 document knowledge base pilot

Preparation and retrieval were evaluated. Generation and independent answer-quality acceptance remain open. See [STAGE12-QA](validation/STAGE12-QA.md).

## Stage 12 resumed pilot
Monitored inference completed for 15 historical and 18 prepared fresh records. Provisional scoring excludes ambiguous S10-13 and repeated Cambridge questions. See docs/validation/STAGE12-QA.md for results and limits. No application defaults changed.


Stage 13 pilot: 100 notice questions, provisional C+ 34/100 and Stage 12 hybrid 59/100 fully correct. Independent human review and broader specification testing remain open. See [STAGE13-QA.md](validation/STAGE13-QA.md).

Aşama 14 deneysel alan çıkarımı ve değerlendirmesi tamamlandı. Yeni belgelerde üstünlük gösterilmedi. [Rapor](validation/STAGE14-QA.md).

## Presentation pages — 2026-12-22

The [demo guide](DEMO.md#presentation-pages) describes the new opening page,
architecture, live flow, results and limitations. Saved results distinguish
the fixed-chunk recall trade-off, reranking costs, prompt coverage, adapter
training and the separate two-step extraction gain. The examples are selected
illustrations from different runs, not an accuracy sample. The loss history
contains only numeric training and validation observations. The final evaluation
of the reloaded best checkpoint is excluded.

Local CPU-only checks used Streamlit 1.68 with scoped answers and no model
inference. `python -m unittest discover -s tests -v` ran 703 tests with three
skips and no failures. `python scripts/validate_tasks.py` reported 38 tasks,
14 requirements and zero errors. Headless Chrome checks covered all seven
Results tabs and the three other saved presentation pages at 1440 × 900 with
the sidebar open. The full captures used the measured content height.
No new training, independent evaluation or human approval was performed.

## Live demo and Tools layout — 2026-12-22

The Windows CPU walkthrough used the isolated offline demo with reranking on.
For the synthetic Demo SME profile, changing average turnover from EUR 500,000
to EUR 700,000 changed the EuroHPC draft expression. All ten examined criteria
remained Unknown. The scoped answer returned insufficient evidence. The
administrative document ranked first on page 17, and the interface showed
its passage for review only. No generative model ran. A separate AppTest
checked the extraction layout with the saved `ec_f1` reference.

Headless Chrome at 1440 × 900 with the sidebar open placed the bottom of
Save profile at 580.875 CSS pixels. All twelve views were inspected at
device scale 1.5, extending the viewport for longer pages.
`python -m unittest discover -s tests -v` ran 704 tests with three skips
and no failures. `python scripts/validate_tasks.py` reported 38 tasks,
14 requirements and zero errors.

## Simplified result pages and model check — 2026-12-22

Each presentation page now shows its main chart or list and a few short lines.
The full tables and explanations moved to one collapsed **Details** section per
page or tab. No comparison was removed.

One guarded GPU walkthrough of the new interface completed on an RTX 4060 8 GB.
For "What is the minimum annual turnover required?" on EUROHPC/2026/OP/0004 with
reranking on, Qwen2.5-3B-Instruct gave both EUR 650,000 alternatives and cited
page 17. For `ec_f1`, the base model chose latest-year turnover without a
currency. The fine-tuned two-step method returned the two-year average of at
least EUR 12,000,000. Peak RAM was 67 percent, peak GPU memory 3,646 MiB and
peak temperature 46 C. An earlier start stopped before loading the model because
the browser script did not open **Answer settings**. This is a single
walkthrough, not an accuracy measurement.
`python -m unittest discover -s tests` ran 709 tests with three skips and no
failures.

## Reranking in the app — 2026-12-22

Reranking is now on by default in the app. Its cross-encoder rank is fused with
the search rank (reciprocal rank fusion, k=60); `search(rerank_mode='replace')`
remains the default for recorded experiments. On the same 19 development
questions with the app's settings, the fused order left top-three recall
unchanged (0.947), helped 2 questions (D05, D13), lost 1 (D10) and left 16
unchanged. The reranker alone lowered MRR@5 (0.855 without it, 0.741 alone), so
it is kept only as a second check, not as evidence of better ranking overall.
These questions were used while improving the search. Numbers are in
`results/retrieval/app_settings.json`, reproducible with
`scripts/run_app_retrieval_eval.py`. The demo's EUROHPC question keeps page 17
first with reranking on and off.


## Held-out test and fallback search — 2026-12-23

**What was tested.** Ten EU tender documents that the project had not used. Twelve PDFs were downloaded and two were rejected (`results/heldout/manifest.json`). The set has 36 questions (29 answerable, 7 without an answer) and 36 extraction clauses. Questions, reference answers and scoring rules were locked before the model ran. An AI assistant wrote the questions, reference answers and labels, and proposed the grades. On 26 December the team recorded that it checked them and changed no grade.

**Results.**
- Question answering, first run (the independent result): 16 of 29 answerable questions fully correct, 3 partly correct, 1 wrong, 9 with no answer, 0 invented. The evidence page was in the top five for 29 of 29.
- The same questions after the fallback search: 19 of 29 fully correct, 6 with no answer. This is not independent, because the fix was designed from these errors.
- Clause extraction, core F1 on 36 clauses: base 15.8%, fine-tuned 81.2%, two-step with enforced format 77.1%. Neither fine-tuned model gave a weight expression for the six award-weight clauses.
- The 95% Wilson interval for the first run is 37.5% to 71.6%.

**Change in code.** `core/generation/answer.py`: when the first pass returns N or NONE, `generate_answer` runs a fallback search. The model judges whole sentences from up to five retrieved pages, one by one. The sentence with the highest margin above `FALLBACK_MARGIN = 0.0` is shown as a long quotation with the note "Source quotation from a broader search. Review the cited page." The fallback is switched off with `fallback=False`. Tests are in `tests/test_answer_fallback.py`. The results page reads the saved numbers in `results/heldout/`.

**Tests.** Before the fix (earlier run): 727 tests, OK, 3 skipped. After this change: 746 tests, OK, 3 skipped (743 passed). Command: `python -m unittest discover -s tests -p "test_*.py"` with `PYTHONUTF8=1`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` and `CUDA_VISIBLE_DEVICES=-1`. Without `PYTHONUTF8=1`, two tests failed on JSON files read with the Windows default codepage. The rerun with it passed. The log is in the held-out evidence folder (`duzeltme/tests_final.log`).

**Demo rehearsal (23 December).** Steps a to d as expected. Step e, a fallback answer, partly as expected. Step f as expected for the evidence. Fallback answers appeared as long source quotations with the note "broader search" and no short answer. Peak RAM 62.4%, lowest free memory 5.73 GiB, peak GPU memory 3,646 MiB. Rehearsal notes are in the held-out evidence folder (`duzeltme/demo`).

**Not verified.** Independent external grading of the questions and answers. The effect on other new tenders. Whether every fallback quotation is right. The rehearsal ran once.

**Still open.** Independent review of the held-out grades and of the fallback answers. The fallback stays on by default until that review. If reviewers reject it, set `fallback=False`.

## Teammate Windows demo setup — 2026-12-23

Added `scripts/setup_demo.ps1` (one-command installer, checks, idempotent steps), `START_DEMO_SETUP.bat` and `START_DEMO.bat`, exact pins in `requirements-demo/`, an assets zip builder, `docs/TEAMMATE_SETUP.md` and `tests/test_demo_setup.py`. The offline checks pass. A test install into a separate folder on the reference PC completed steps 1 to 5 and the small model downloads, then was stopped during the Qwen download. It showed a parallel-download error on Windows without symlink rights (fixed and retested) and a dropped PyTorch download (one retry added). Steps 7 and 8 and the demo from a new install have not run.

## Offline demo startup

The launcher and setup check no longer require 5 GiB of free RAM to start.
The full demo still checks the runtime resource limits before launch and during
execution, including less than 1 GiB available RAM, commit, GPU
temperature and disk reserve. Mocked launcher tests cover startup with 4 GiB
and rejection at the existing limits. The regression suite passed 751 tests
(28 skipped) and task validation reported zero errors. No desktop or model
launch was performed for this change.

## Presentation copy

Presentation pages, Results tabs, Live demo steps and Tools headers now use
speaker-friendly English descriptions. Existing charts, detailed evidence and
interactive controls remain available. The Advanced RAG page distinguishes
the earlier Run 2 chart from the current app's development-set Recall@3.

With the project venv, app/retrieval package paths and `PYTHONUTF8=1`,
`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` and
`CUDA_VISIBLE_DEVICES=-1`, `python -m unittest discover -s tests` ran
760 tests with three skipped and no failures. `python scripts/validate_tasks.py`
reported 38 tasks, 14 requirements and zero errors. Presentation navigation
was checked with Streamlit AppTest. A GPU or projector walkthrough was not run.
## Source-linked requirement review

The Review page can link a human decision to a stored requirement and its exact
document, page, procedure, lot, version and excerpt. Requirements and Scenario
use the latest linked decision. Unlinked candidates and incomplete expressions
remain unknown. Original extracted rows and review events are retained.

The local demo records the user's review of EuroHPC F1's numerical threshold
on administrative page 17. The consolidated basis and audited-account evidence
still require separate examination. The local demo now has 23 source-linked
reviewed rules across six procedures. Earlier summary decisions remain in the
review history. Rules with complex conditions require scoped facts and, where
marked, separately reviewed evidence. The optional training recommendation
does not count as a mandatory barrier. Entity aggregation and actual evidence
require separate review.
Presentation views omit reviewer names while the review history retains them.

## Presentation notice metadata

The three demo procedures use a separately seeded public metadata catalog in
`database/demo_notice_metadata.json`. Notice numbers, publication dates, buyers,
buyer countries and estimated values come from the linked TED XML notices.
Deadline sources and differences from the original notices are recorded in the
catalog. The Notice view shows linked source documents and moves lot, version
and document review status into Details. The 300-notice sample and existing
review events remain unchanged.

## Public submission documentation check

On 2026-12-27 the repository was made public and its development issue tracker retired. The task manifest retains its original task IDs, dependency states and validation requirements. The demo release remains available with the same asset checksum. The documentation link audit checked relative file targets across 198 Markdown files and found no missing tracked targets; no direct deleted-issue URLs remain in tracked Markdown/JSON/YAML. The local project environment ran `python -m unittest discover -s tests -q` (777 tests, 3 skipped, no failures) and `python scripts/validate_tasks.py` (38 tasks, 14 requirements, zero errors). `python scripts/validate_eval.py --no-pdf` passed structure validation with 22 source-quote checks skipped by that option. These checks cover documentation and regression tests, and do not replace independent final validation.

## Submission check — 2026-12-27

- The statement on how the held-out questions, labels and grades were made (AI assistant wrote and proposed, team checked) is back in the README, app, demo guide and result files. No metric or grade changed.
- `scripts/monitor_gpu_job.py` stopped the demo at start on a PC whose NVIDIA driver reports decimal GPU values (`44.93`). Values are now rounded up, so the temperature and memory limits stay as strict as before. Invalid values still stop the run.
- The installer completed all eight steps on a second Windows PC (RTX 4060 Laptop, 16 GB RAM) on 25 December. The app pages opened after the fix above. The model did not finish loading there: the monitor stopped the run with `commit reserve` (80% of Windows commit memory) while other programs were open. A model answer from a new install is still unconfirmed.

## Evaluation disclosure wording — 2026-12-27

The project owner clarified that the team conducted the evaluations. The presentation and summary wording now reflects that clarification, and the AI coding assistance disclosure remains in the README and presentation. Recorded metrics, raw evaluation inputs and outputs, and source provenance records were preserved. The project environment ran `python -m unittest discover -s tests -q` (777 tests, 3 skipped, no failures) and `python scripts/validate_tasks.py` (38 tasks, 14 requirements, zero errors).

## Extraction presentation layout — 2026-12-28

The standard offline demo now shows extraction results and source warnings without the company-fact entry and preliminary assessment. The additional-tools launcher retains these controls. With `PYTHONUTF8=1`, `python -m unittest discover -s tests -q` ran 778 tests (3 skipped, no failures), and `python scripts/validate_tasks.py` reported 38 tasks, 14 requirements and zero errors. The new UI regression test covers both launcher modes with a simulated extraction; the live model was rehearsed before the layout change. Human review is pending.

## Saved scenario form — 2026-12-28

The Live demo comparison selector loads the last selected scenario into the edit form, including its changed facts and investment cost. Comparison continues to use all selected saved scenarios. A headless browser test against a temporary copy of the live demo database loaded the average-turnover, ISO 27001 and latest-year-turnover scenarios, cleared prior fields, and displayed the comparison. `PYTHONUTF8=1` and `python -m unittest discover -s tests -q` ran 779 tests (3 skipped, no failures); the four focused `test_app_flow.py` tests passed again after adding a company-switch check. `python scripts/validate_tasks.py` reported zero errors. Human review is pending.

The standard demo's Tools menu now contains Notices and Requirement extraction. Source search remains available through the additional-tools launcher, and the Question tab remains part of Live demo. The 25 results/navigation tests and the full suite of 779 tests (3 skipped, no failures) passed after the sidebar adjustment. Task manifest validation passed.

The Live demo Question input now starts without a suggested question. All four focused flow tests and the full suite of 779 tests (3 skipped, no failures) passed, and task manifest validation reported zero errors. Human review is pending.

## Presentation explanations — 2026-12-28

The standard demo now states why MiniLM and Qwen2.5-3B were chosen, how section chunks are built, the chunking trade-off, how the synthetic training examples were made and what fine-tuning contributes. No metric, chart or default changed. The full suite of 780 tests (3 skipped, no failures) passed, and task manifest validation reported zero errors. The Architecture page and the Chunking and Fine-tuning tabs were viewed in a browser on a CPU demo with a copied state. A CPU search on a copied database kept EuroHPC page 17 first before and after reranking. No generative model ran. Human review is pending.

A follow-up check against the course brief added short statements to the standard demo: what the language models add beyond search, why the retrieval techniques suit tender text, what the advanced prompt changes, the LoRA settings, the 30 reviewed test cases by difficulty, and a privacy line. `docs/EVALUATION_PLAN.md` now records the 2026-12-13 human verification of those cases. The GPU demo was also exercised: EuroHPC and EUSPA answers cited the expected pages, the EuroHPC turnover scenarios changed to Satisfied, live TED search returned 25 notices (not saved), and base versus fine-tuned extraction ran on the EC page 20 excerpt. The full suite of 780 tests (3 skipped, no failures) passed again, and task manifest validation reported zero errors. Human review is pending.
