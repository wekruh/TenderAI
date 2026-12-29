# TenderAI

TenderAI is an academic prototype that helps people inspect public tender documents and compare hypothetical company changes with examined requirements.

Public tenders can spread requirements across notices and long PDF specifications. Finding the right passage is difficult, and a missing fact cannot be treated as proof that a company qualifies. TenderAI links answers and extracted requirements back to their sources so people can inspect them.

This project was built for SENG 378 Generative AI at OSTIM Technical University, December 2026. It is not legal advice and does not make eligibility decisions.

## Screenshot

![TenderAI live answer with cited source passages](docs/figures/fig5_live_answer.png)

*A live answer with source citations for the reader to check.*

## What it does

- Answers questions about tender documents and shows cited pages and passages.
- Suggests structured requirements from document excerpts for human review.
- Compares hypothetical company investments with examined historical criteria in TenderGrowth. Unknown facts remain unknown.
- Searches current TED notices through the live TED service.

## How it works

![TenderAI system architecture](docs/figures/fig1_architecture.svg)

The diagram shows the current application architecture: local documents and indexes support retrieval, while models generate answers or suggest requirement structure. Fixed rules handle scenario comparisons and evidence checks.

- **Interface:** Streamlit, with presentation pages and workflow tools.
- **Storage and retrieval:** SQLite, Chroma, sentence-transformer embeddings, hybrid search, page context, and optional reranking.
- **Answering:** The default/earlier model is Qwen2.5-1.5B-Instruct. The Windows GPU demo uses Qwen2.5-3B-Instruct in 4-bit, without an adapter, with retrieved source text and citation checks.
- **Requirement extraction:** The default/earlier model is Qwen2.5-1.5B-Instruct. The Windows GPU demo uses Qwen2.5-3B-Instruct in 4-bit with the adapter; a deterministic engine evaluates known facts.
- **Notice search:** TED API.

## Results

| Experiment | Result | Source |
| --- | --- | --- |
| Retrieval, 19 development questions: dense fixed chunks → app settings | Recall@3: 0.632 → 0.947; MRR@5: 0.605 → 0.842 | [app settings retrieval results](results/retrieval/app_settings.json) |
| Notice questions, same 100 questions: Document knowledge base → final evidence verification | Fully correct: 59 → 76; wrong: 7 → 3 | [QA summary](results/qa/summary.json) |
| Fine-tuning, same 22 real excerpts examined during development | Qwen2.5-3B-Instruct core F1: 19.35% base → 59.09% fine-tuned → 71.11% with evidence step and enforced format | [V5 summary](results/v5/summary.json) |
| Fine-tuning, same 36 clauses from ten unused tender documents | Qwen2.5-3B-Instruct core F1: 15.8% base → 81.2% fine-tuned; 77.1% with evidence step and enforced format | [held-out summary](results/heldout/summary.json) |
| Held-out test, 29 answerable questions | 16 fully correct, 1 wrong, 0 invented | [held-out summary](results/heldout/summary.json) |

These are small samples. Most sets were used during development. An AI assistant proposed the grades and wrote the held-out test; the team checked both. The held-out test is small, so it is a first check, not an accuracy claim.

## Demo and fine-tuning assets

The [demo release](https://github.com/wekruh/TenderAI/releases/tag/demo-assets-v1) includes the trained QLoRA adapter and prepared data for the Windows demo. Follow the [Windows setup guide](docs/TEAMMATE_SETUP.md) and [live demonstration guide](docs/DEMO.md). The adapter is for non-commercial research and evaluation.

## Quick start

Use Python 3.12. Bootstrap downloads nine public PDFs, checks their recorded hashes, and builds local data and indexes. The source PDFs, model weights, and trained adapter are not stored in Git.

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/bootstrap.py
streamlit run app/main.py
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/bootstrap.py
streamlit run app/main.py
```

Search, the interface, and fixed-rule scenario comparison can run without a GPU. For model-based answers, install `python -m pip install -r requirements-model.txt`; model weights download on first use. The optional 4-bit Qwen2.5-3B extraction path requires an NVIDIA GPU. See [demo instructions](docs/DEMO.md), [data access notes](docs/DATA_ACCESS.md), and [teammate setup](docs/TEAMMATE_SETUP.md). The installer completed on a second Windows PC; a model answer from a new install is not yet confirmed.

## Reproduce the experiments

These commands use scripts present in the repository. They may need local data or model files produced by bootstrap or an earlier experiment.

```bash
python scripts/validate_eval.py
python scripts/run_rag_experiments.py
python scripts/run_rag_experiments.py --generate
python scripts/package_kaggle_run.py
```

`run_rag_experiments.py` writes results under `results/rag/` by default. Fine-tuning instructions and the training command are in [finetune/README.md](finetune/README.md); training requires suitable GPU resources. Existing result files document completed runs and their limits.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Repository layout

| Folder | Contents |
| --- | --- |
| `app/` | Streamlit pages and interface components |
| `core/` | Retrieval, generation, and comparison logic |
| `database/` | Local storage and review records |
| `docs/` | Setup, design, evaluation, and project notes |
| `finetune/` | Fine-tuning data tools, scripts, and instructions |
| `results/` | Saved experiment summaries and metrics |
| `scripts/` | Bootstrap, evaluation, and experiment commands |
| `tests/` | Automated tests |

## Limitations

- Sources and extracted requirements can be incomplete, outdated, or ambiguous. Check the cited document and page.
- Model answers and extraction outputs can be wrong. A citation does not prove that a claim follows from its source.
- Draft requirements are not human-reviewed records. Unknown evidence cannot establish eligibility.
- TenderGrowth compares only the criteria available to it. It does not establish complete eligibility, estimate winning chances, or predict contract awards.
- Results use small samples, and most evaluation sets were involved in development. The held-out evaluation is also small and its questions and grades were AI-assisted and checked by the team.
- TED access and source PDF availability depend on external services and publishers.

## Use of AI tools

Claude and Codex helped write code, tests, and documentation. The team is responsible for the result.

## Data and licences

TED notices and tender documents belong to their publishers. Check the applicable source terms before reuse or redistribution. Qwen2.5-3B-Instruct is under the Qwen Research License, which is non-commercial. No licence has been chosen for the code yet.

## Authors

Mehmet Yiğit Er

Mohammed Mustafa Kareem Kareem
