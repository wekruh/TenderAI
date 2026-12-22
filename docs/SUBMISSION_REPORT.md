# TenderAI
## Academic project report
**December 2026 | Review draft, updated 19 December**

Current decision safety results are in [DECISION-SAFETY-2026-12-16](validation/DECISION-SAFETY-2026-12-16.md). The walkthrough in section 05 describes the later isolated browser check.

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
The repository includes a historical snapshot of 300 TED notices. It is a bounded sample across 12 month windows and is not representative of the entire market. On 19 December the live TED client returned five notices for CPV 72000000 in November 2026. An isolated SQLite store inserted five and updated five on repetition with no duplicate rows. This demonstrates a live data contribution beyond the document corpus. The bootstrap process downloads nine official PDFs and checks their recorded SHA-256 hashes. Source PDFs and model weights are excluded from Git.

### Ingestion and identity
Document pages are extracted and indexed in fixed-size and section-based chunks. Document records carry source links and available procedure, lot and version information. Some relationships remain unverified or unknown. Scoped search excludes documents whose selected scope dimensions cannot be established. One recorded document lacks a procedure reference and cannot be included in procedure-scoped retrieval.

### Labels and review
The evaluation set contains 30 human-verified cases, including structured, document, multi-source, insufficient-evidence and scope cases. A named reviewer verified these cases and 22 real extraction labels on 13 December. Local validation on 16 December found all 22 evaluation quotes on their recorded PDF pages. The review does not cover the entire machine-generated candidate queue.

### Separation
Synthetic examples train the V5 extraction model. The 22 real excerpts were excluded from that training but repeatedly inspected during development, so they cannot serve as an independent final test. The historical leakage check found zero pairs under its eight-word shingle rule. This cannot rule out semantic overlap. The v2 synthetic test was consulted during data design, so its scores are optimistic.

Evidence: docs/SOURCE_DOCUMENTS.json, data/eval/eval_cases.jsonl, data/reviews/2026-12-13_review.csv, results/run2/README.md and docs/validation/LIVE-TED-AND-EVALUATION-2026-12-19.md.
<!-- pagebreak -->
# 03 / Retrieval experiments
### Method
Run 2 indexed nine documents using 2,636 fixed and 2,730 section chunks. Nineteen questions with page evidence were used for retrieval comparisons. Recall at k measures the share of gold pages retrieved. MRR at 5 rewards an early gold-page hit. The same question set was used across configurations.

### Results
Dense fixed chunks achieved MRR@5 of 0.355 and recall@5 of 0.579. Dense section chunks achieved 0.392 and 0.526. Hybrid retrieval with parent context reached 0.526 and 0.658. Adding the procedure filter reached 0.581 and 0.684. The unscoped reranker configuration reached MRR@5 of 0.461. All 855 recorded reranking scores were finite.

### Prompt comparison
The generation comparison used 20 questions per configuration. After citation-parser correction, the scoped advanced prompt cited a gold page in 0.474 of applicable cases and had an unsupported-citation rate of 0.000. The scoped baseline cited a gold page in 0.053 and had an unsupported-citation rate of 0.200. These are citation metrics. Answer-point coverage uses token overlap and cannot establish semantic correctness.

### Interpretation
Hybrid search and procedure filtering performed well on this small set. The general reranker reduced MRR in this experiment. The cross-encoder is optional in the application and was disabled in the latest browser smoke. The separate natural-question experiment found lower MRR with reranking. A local prompt experiment found that the experimental revision failed the support check on the EuroHPC example. The original prompt remains the default.

Evidence: results/run2/rag/summary.md, results/run2/rag/generation_rescored.json and docs/validation/PROMPT-local.md.
<!-- pagebreak -->
# 04 / Generative fine-tuning
### Training
The local V5 run adapted Qwen2.5-3B-Instruct with QLoRA NF4 on 2,010 synthetic training examples and 46 validation examples. Two epochs completed in 4,554.7 seconds. Training loss was 0.01998 and best validation loss 0.00132349 at step 400. Exported adapter tensors matched the selected checkpoint. These low synthetic losses do not establish real-world accuracy.

### Paired comparison

The same 22 inspected real development excerpts and settings were used for the base model and V5 adapter. The single-stage adapter comparison is the effect of fine-tuning; the later two-stage schema-constrained F method is a separate inference-method result. The excerpts were inspected during development and are not an independent test.

| Metric | Base | V5 adapter |
|---|---:|---:|
| Core F1 | 19.35% | 59.09% |
| Precision | 14.63% | 56.52% |
| Recall | 28.57% | 61.90% |
| Exact match | 0% | 27.27% |
| Schema validity | 27.27% | 77.27% |

The two-stage schema-constrained F inference method reached 71.11% Core F1, 66.67% precision, 76.19% recall, 31.82% exact match and 100% schema validity. Its gain from 59.09% to 71.11% is attributable to the inference method, not fine-tuning alone. These reused excerpts do not establish independent generalization. V6 and V7 and the scoped V8 continuation did not produce a convincing independent gain. The V9 pilot does not justify a full training run. The earlier 1.5B Run 2 remains a separate historical experiment. The demo launcher selects V5 F by default; the plain application does not.

Evidence: [paired base/V5 comparison](validation/FINE-TUNING-PAIRED-2026-12-19.md), [V5 F-H inference experiments](validation/V5-FGH-EXPERIMENTS.md), docs/validation/V5-WINDOWS-TRAINING-2026-12-17.md, docs/validation/V9-RESUMED-PILOT-2026-12-19.md and docs/validation/BROWSER-FLOW-CHECK.md.

<!-- pagebreak -->
# 05 / Integrated evaluation
### Browser walkthrough
An isolated real Chrome/Streamlit run uploaded and indexed two public PDFs, generated a cited English answer, exercised CUDA NF4 V5 F extraction and displayed a synthetic company scenario and Growth comparison. The comparison used two machine-extracted draft records. This verifies the exercised path, with reranking off. The citation guard checks retrieved references and does not establish full semantic support. The walkthrough does not establish complete eligibility.

### Retrieval and response limitations
The separate real ingestion diagnostic processed nine PDFs. Scoped BM25 found the gold page in 15 of 22 excerpts. In a distinct 19-question natural-query comparison, 160-word hybrid search achieved Hit@5 14/19 versus BM25 12/19. A cross-encoder achieved 14/19 with lower MRR and higher latency than hybrid. A five-PDF QA diagnostic found and cited four gold pages and abstained once using the base model. These small development comparisons do not establish generalization.

### Decision safety
TenderGrowth compares hypothetical changes against examined criteria only. Missing facts or unreviewed evidence remain unknown. Strict source checks accepted three of five examined records and skipped two mismatches. The browser smoke does not establish independent semantic accuracy or complete eligibility. The regression run after the resumed pilot ran 385 tests with six skipped and no failures.

Evidence: docs/validation/BROWSER-FLOW-CHECK.md, docs/validation/CPU-RAG-RETRIEVAL.md, docs/validation/V9-RESUMED-PILOT-2026-12-19.md and docs/DEMO.md.
<!-- pagebreak -->
# 06 / Limitations and delivery
### Risks
Notice-to-document links, lot and version mappings are incomplete. The candidate queue contains unreviewed machine extractions. Model output may omit conditions or invent details. Citation checks match names, pages and selected numeric or named anchors and cannot prove semantic entailment. Results apply only to examined criteria. The prototype has no authenticated reviewer identity or shared live database.

### Demo setup and reproduction
Install the dependencies in README.md and run python scripts/bootstrap.py --with-draft-requirements. Install requirements-model.txt for generation and place the supplied adapter under models/tenderai-adapter/. Start Streamlit with streamlit run app/main.py. The one-command demo is `scripts/start_demo.ps1`; by default it uses CUDA NF4 with the V5 adapter for F-method extraction and base Qwen2.5-3B for answers. Use `-Cpu` for the CPU path. Answers show a source quotation, optionally preceded by a short generated answer. Deterministic checks hide that generated answer when they fail. The walkthrough is in docs/DEMO.md; validation commands are `python -m unittest discover -s tests -v`, `python scripts/validate_eval.py --strict` and `python scripts/validate_tasks.py` (initial setup needs network access and disk space).

### Delivery checklist
The code, setup instructions, experiment outputs and demo guide are available in the repository. The report is a review draft. The adapter is distributed separately through an authorized channel. Do not commit weights, private company records or source PDFs without permission. A reviewer should inspect source mappings, representative failures, the live workflow and the requirement traceability before submission.

### Approval
The university submission date recorded in the project brief is 27 December 2026. Presentations are scheduled for 29 and 30 December. Independent phase validation and VAL-FINAL remain open. The team must review the evidence, resolve material failures and approve the final package. This report does not record an approval.

Evidence: docs/ASSIGNMENT_REQUIREMENTS.md, docs/VALIDATION_FRAMEWORK.md and docs/PROJECT_STATUS.md.
<!-- pagebreak -->
# 07 / Design choices and examples
### Models and chunking
The retrieval experiment used `sentence-transformers/all-MiniLM-L6-v2` for embeddings and `cross-encoder/ms-marco-MiniLM-L-6-v2` for optional reranking; the cached snapshots and CPU benchmark identify both. **Design reasoning:** the embedding model is small and fast on CPU, a practical fit for local retrieval; its English-centred training and short input window make Turkish and long pages weaker. The cross-encoder offers a second-stage query/passage score, but measured reranking reduced MRR in the Run 2 unscoped comparison and added latency in the later CPU natural-question test. The generator options include Qwen2.5 1.5B and 3B; the recorded V5 3B run loaded NF4 on an 8 GB GPU. **Design reasoning:** locally stored weights and 4-bit loading make local inference feasible on modest hardware, while reduced precision and small models do not guarantee answer quality.

`core/ingestion/pipeline.py` defines fixed chunks of 900 characters with 150-character overlap and section chunks up to 900 characters (oversize paragraphs split without overlap). Run 2 measured dense fixed MRR@5 0.355/recall@5 0.579 and dense section 0.392/0.526. Hybrid with fixed chunks and parent pages reached 0.526/0.658; scope filtering raised this to 0.581/0.684. **Design reasoning:** fixed chunks preserve predictable overlap at boundaries; the observed hybrid gain and simpler default path support keeping fixed as default, while section chunks remain an option.

### Graded topics

| Topic | Evidence in this report |
|---|---|
| Chunking, embedding and retrieval | Run 2 retrieval table: dense fixed/section, hybrid with parent context, scope filter and reranking metrics. |
| Evaluation | Run 2 retrieval table and paired fine-tuning table; the 22 excerpts were repeatedly inspected and are not independent test evidence. |

### Retrieval and prompts
Hybrid search combines lexical BM25 matching with dense semantic ranking through reciprocal rank fusion, covering exact tender terms and paraphrases. Parent-page context can restore surrounding qualifications split across chunks. Procedure scope filtering prevents similarly worded requirements from another tender from competing; in Run 2 it improved MRR and reduced query time. These are fit-for-task reasons supported by the small recorded comparisons, not proof of general performance.

The baseline prompt asks for evidence-only JSON and abstention, but does not require citations or preserve alternatives. The advanced prompt adds direct answering, preservation of operators, periods, currency and AND/OR alternatives, explicit handling of missing details, and a citation check requiring the cited page to contain the stated conditions. In Run 2 (20 questions), scoped advanced cited a gold page in 0.474 with unsupported-citation rate 0.000 after parser correction; scoped baseline was 0.053 and 0.200. Coverage is a token-overlap heuristic; these citation scores do not establish semantic correctness.

### Run 2 extraction on real excerpts
These 22 human-verified real excerpts were excluded from training but were inspected repeatedly during development; this is not independent testing. This earlier Qwen2.5-1.5B experiment is distinct from the later V5 3B result above.

| Metric | Base | 6-shot | Fine-tuned v2 |
|---|---:|---:|---:|
| Schema valid | 0.136 | 0.182 | 0.818 |
| Core condition F1 | 0.000 | 0.286 | 0.545 |
| Exact match | 0.000 | 0.000 | 0.182 |

### Recorded real examples
| Outcome | Example | Recorded finding | Source |
|---|---|---|---|
| Unsuccessful | `euspa_t5` | Fine-tuned extraction dropped the alternative "or be ISO 27001 compliant." | `results/run2/README.md` |
| Unsuccessful | `budg_ffc` | Foreign-subsidy notification duty became an invented EUR 4,000,000 turnover rule. | `results/run2/README.md` |
| Successful | `ec_f1`, `hpc_t1` | Exact matches for turnover F1 and HPC T1 are reported. | `results/run2/README.md` |
| Successful | demo-02 | Answer complete for requested threshold and period; expected page was in top five. | `docs/validation/DEMO-QA-SOURCE-CHECK-2026-12-19.md` |
| Unsuccessful | demo-08 | Wrong passage: staff security experience replaced company guarding experience. | `docs/validation/DEMO-QA-SOURCE-CHECK-2026-12-19.md` |
| Correct abstention | D02 | Retrieval missed the gold page, so the system abstained. | `docs/validation/APP-REAL-FLOW-CHECK.md` |

### Privacy, security and resources
Inference and review records are local; the cited tender corpus consists of public documents, while company examples used in demonstrations are synthetic. Document text is treated as untrusted evidence and must not override instructions; citations and support checks still cannot establish semantic truth. NF4 loading reduces GPU memory use in the recorded V5 run, while resource guards remain in place. Public-source use and synthetic company data do not remove the need to protect local databases, model artifacts and any future private inputs.

Evidence: `core/ingestion/pipeline.py`, `core/generation/answer.py`, `prompts/baseline.txt`, `prompts/advanced.txt`, `results/run2/README.md`, `results/run2/rag/summary.md`, cached model snapshots under `%LOCALAPPDATA%/TenderAI-retrieval-models`, `docs/validation/CPU-RAG-RETRIEVAL.md`, `docs/validation/DEMO-QA-SOURCE-CHECK-2026-12-19.md` and `docs/validation/APP-REAL-FLOW-CHECK.md`.
