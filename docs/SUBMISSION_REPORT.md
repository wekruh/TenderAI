# TenderAI
## Academic project report
**December 2026 | Review draft**

Current decision safety results are in [DECISION-SAFETY-2026-12-16](validation/DECISION-SAFETY-2026-12-16.md). The walkthrough counts in section 05 describe pre-fix behavior.

### Purpose
TenderAI is a local research prototype for software SMEs examining public procurement documents. It brings notice search, source-backed requirement inspection, company facts and hypothetical investment comparisons into one workflow. The central question is which examined criteria change when a company changes a fact. The application does not predict contract awards or establish complete legal eligibility.

### User workflow
A user creates a company profile, selects a procedure, inspects the requirements and their source pages, and compares a hypothetical scenario. The deterministic engine reports satisfied, not satisfied, unknown or not applicable. Missing evidence and missing facts remain unknown. A procedure-scoped question can retrieve passages and optionally generate a cited answer.

### Architecture
Streamlit provides the interface. SQLite stores notices, document metadata, pages, requirements and local review events. Chroma stores embeddings for semantic retrieval. BM25 and dense rankings can be combined with reciprocal rank fusion. Parent-page context and a cross-encoder are optional retrieval stages. Qwen produces answer text or proposes structured requirements with a LoRA adapter. The decision engine evaluates structured facts separately.

### Scope
The prototype operates on local records and public procurement sources. The interface labels draft requirements and hypothetical facts. It is intended for an academic demonstration and further review. The project has not received final submission approval.

Evidence: README.md, docs/PRD.md and docs/TECHNICAL_ARCHITECTURE.md.
<!-- pagebreak -->
# 02 / Data and provenance
### Sources
The repository includes a historical snapshot of 300 TED notices. It is a bounded sample across 12 month windows and is not representative of the entire market. The live TED client can query notices separately. The bootstrap process downloads nine official PDFs and checks their recorded SHA-256 hashes. Source PDFs and model weights are excluded from Git.

### Ingestion and identity
Document pages are extracted and indexed in fixed-size and section-based chunks. Document records carry source links and available procedure, lot and version information. Some relationships remain unverified or unknown. Scoped search excludes documents whose selected scope dimensions cannot be established. One recorded document lacks a procedure reference and cannot be included in procedure-scoped retrieval.

### Labels and review
The evaluation set contains 30 human-verified cases, including structured, document, multi-source, insufficient-evidence and scope cases. A named reviewer verified these cases and 22 real extraction labels on 13 December. Local validation on 16 December found all 22 evaluation quotes on their recorded PDF pages. The review does not cover the entire machine-generated candidate queue.

### Separation
Synthetic examples train the extraction model. Real excerpts are held out for the headline comparison. The leakage check found zero training/test pairs under its eight-word shingle rule. This check cannot rule out every semantic overlap. The v2 synthetic test was consulted during data design, so its scores are optimistic.

Evidence: docs/SOURCE_DOCUMENTS.json, data/eval/eval_cases.jsonl, data/reviews/2026-12-13_review.csv and results/run2/README.md.
<!-- pagebreak -->
# 03 / Retrieval experiments
### Method
Run 2 indexed nine documents using 2,636 fixed and 2,730 section chunks. Nineteen questions with page evidence were used for retrieval comparisons. Recall at k measures the share of gold pages retrieved. MRR at 5 rewards an early gold-page hit. The same question set was used across configurations.

### Results
Dense fixed chunks achieved MRR@5 of 0.355 and recall@5 of 0.579. Dense section chunks achieved 0.392 and 0.526. Hybrid retrieval with parent context reached 0.526 and 0.658. Adding the procedure filter reached 0.581 and 0.684. The unscoped reranker configuration reached MRR@5 of 0.461. All 855 recorded reranking scores were finite.

### Prompt comparison
The generation comparison used 20 questions per configuration. After citation-parser correction, the scoped advanced prompt cited a gold page in 0.474 of applicable cases and had an unsupported-citation rate of 0.000. The scoped baseline cited a gold page in 0.053 and had an unsupported-citation rate of 0.200. These are citation metrics. Answer-point coverage uses token overlap and cannot establish semantic correctness.

### Interpretation
Hybrid search and procedure filtering performed well on this small set. The general reranker reduced MRR in this experiment. A default change remains a team decision. A local prompt experiment found that the experimental revision failed the support check on the EuroHPC example. The original prompt remains the default.

Evidence: results/run2/rag/summary.md, results/run2/rag/generation_rescored.json and docs/validation/PROMPT-local.md.
<!-- pagebreak -->
# 04 / Generative fine-tuning
### Training
Qwen2.5-1.5B-Instruct was adapted with QLoRA on a Kaggle T4. Run 2 used 1,029 synthetic training examples and 94 validation examples. Training ran for two epochs and 130 steps, taking 25.2 minutes with 7.2 GB peak GPU memory. Overall training loss was 0.033. Validation loss reached 0.0407 at step 60 and ended at 0.0431. Validation loss was monitored without selecting a checkpoint.

### Held-out comparison
The same 22 human-verified real excerpts were scored for the base, six-shot and fine-tuned models. Schema validity was 0.136, 0.182 and 0.818 respectively. Core condition F1 was 0.000, 0.286 and 0.545. Exact match was 0.000, 0.000 and 0.182. All three produced valid JSON, which does not guarantee a valid requirement.

### Failure analysis
The adapted model sometimes dropped an alternative, invented a condition or used the wrong field. For example, the EUSPA certification clause lost an alternative and a foreign-subsidy notification was incorrectly turned into a turnover rule. These errors can change a decision. The extraction screen therefore treats the output as a proposal and requires separate source review.

### Local integration
The supplied PEFT adapter loaded with the app model loader on CPU. In one identical-input comparison, the adapted output passed schema validation and the base output failed. This smoke test does not replace the held-out comparison. The adapter and base weights remain outside Git. Windows CUDA execution has not been verified here.

Evidence: results/run2/finetune/comparison.md, results/run2/README.md and docs/validation/FT-003-local-smoke.md.
<!-- pagebreak -->
# 05 / Integrated evaluation
### Local walkthrough
A headless Chrome session exercised the Streamlit workflow on a temporary database and index copy. The EuroHPC procedure displayed 12 examined requirement rows. A synthetic company with average turnover of EUR 500,000 and latest-year turnover of EUR 600,000 had zero satisfied, one not satisfied and 11 unknown rows. A hypothetical average of EUR 800,000 changed one row to satisfied. The remaining 11 were unknown.

### Source question
The question about minimum annual turnover retrieved five pages. The local model answered EUR 650,000 and cited EuroHPC_admin pages 17 and 20. Page 17 describes alternatives involving the two-year average or latest-year turnover. The answer omitted those alternatives. Matching a citation to a retrieved page cannot establish complete support for every claim. The interface now also shows source context around matching numbers. No browser page errors were observed in the walkthrough.

### Other checks
On 16 December, The regression suite passed 125 tests after the source-context display was added. The task manifest validator reported 38 tasks, 14 requirements and zero errors. Strict evaluation validation passed for 30 cases and 22 PDF quotes. A live TED search returned five notices for the tested date range and CPV code. The API test did not save notices.

### Limits
The walkthrough covers one procedure and a synthetic company. The local database contained six documents and 20 requirement rows, including drafts or partially reviewed rows. The wider Kaggle experiment used nine documents. The evaluation combines component experiments with one integrated walkthrough. A full independent usability and correctness review remains pending.

Evidence: docs/validation/UI-002-local-demo.md, scripts/validate_eval.py and docs/validation/PROMPT-local.md.
<!-- pagebreak -->
# 06 / Limitations and delivery
### Risks
Notice-to-document links, lot and version mappings are incomplete. The candidate queue contains unreviewed machine extractions. Model output may omit conditions or invent details. Citation checks match names, pages and selected numeric or named anchors and cannot prove semantic entailment. Results apply only to examined criteria. The prototype has no authenticated reviewer identity or shared live database.

### Reproduction
Install the dependencies in README.md and run python scripts/bootstrap.py --with-draft-requirements. Install requirements-model.txt for generation and place the supplied adapter under models/tenderai-adapter/. Start Streamlit with streamlit run app/main.py. The walkthrough is in docs/DEMO.md. Run python -m unittest discover -s tests -v, python scripts/validate_eval.py --strict and python scripts/validate_tasks.py. Network access and sufficient disk space are needed for first setup.

### Delivery checklist
The code, setup instructions, experiment outputs and demo guide are available in the repository. The report is a review draft. The adapter is distributed separately through an authorized channel. Do not commit weights, private company records or source PDFs without permission. A reviewer should inspect source mappings, representative failures, the live workflow and the requirement traceability before submission.

### Approval
The university submission date recorded in the project brief is 27 December 2026. Presentations are scheduled for 29 and 30 December. Independent phase validation and VAL-FINAL remain open. The team must review the evidence, resolve material failures and approve the final package. This report does not record an approval.

Evidence: docs/ASSIGNMENT_REQUIREMENTS.md, docs/VALIDATION_FRAMEWORK.md and docs/PROJECT_STATUS.md.
