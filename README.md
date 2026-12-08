# TenderAI

TenderAI is an academic prototype for software SMEs to investigate public tenders and compare hypothetical investments against **examined historical requirements**. TenderGrowth compares scenarios; it does not predict contract wins or establish legal eligibility. Similar tender matching products exist; the precise differentiation is still being assessed.

## Current status

A local Streamlit review/search prototype, SQLite storage, document chunking, experimental dense/BM25 retrieval, reranking and a conservative rules engine exist. A real TED sample and a small MLX LoRA smoke test were run. The complete application, reviewed training dataset, reliable citations, 20-case evaluation and final fine-tuning remain incomplete. See [status](docs/PROJECT_STATUS.md), [known issues](docs/KNOWN_ISSUES.md) and [phase report](PHASE2_REPORT.md).

## Architecture and structure

`app/` Streamlit; `core/ingestion`, `core/retrieval`, `core/decision_engine` processing; `database/` SQLite; `scripts/` data preparation and experiments; `tests/`; `prompts/`; `docs/` planning, assignment and tasks. Target flow: TED + PDF/Word + company SQLite → retrieval/reranking → grounded generation and deterministic scenario evaluation. Details: [architecture](docs/TECHNICAL_ARCHITECTURE.md), [RAG](docs/RAG_PIPELINE.md).

## Setup and execution

Python 3.12 is recommended. `python -m venv .venv` and activate it (`source .venv/bin/activate` on macOS, `.venv\\Scripts\\Activate.ps1` on Windows), then `python -m pip install -r requirements.txt`. Run `python -m unittest discover -s tests -v` and `python scripts/validate_tasks.py`. This setup has been tested only in the existing macOS environment, not a clean clone or Windows.

The current prototype needs local datasets excluded from Git. Read [data setup](docs/DATA_ACCESS.md) before `python -m database.store`, `python -m core.ingestion.pipeline`, `python scripts/link_sources.py`, and `streamlit run app/main.py`. TED collection: `python scripts/collect_ted.py` overwrites cached responses. Embedding and reranker models download on first use; indexing and model evaluation need local resources. The current Qwen path assumes the existing MLX environment: clean setup and Windows inference are not yet verified.

[Fine-tuning plan](docs/FINE_TUNING_PLAN.md) and [Windows guide](verification_phase2/WINDOWS_GPU_TRAINING_GUIDE.md) distinguish untested CUDA from the prior Mac smoke test. [Evaluation plan](docs/EVALUATION_PLAN.md) lists required experiments; passing unit tests or CI is not academic validation. See [roadmap](ROADMAP.md), [assignment matrix](docs/ASSIGNMENT_REQUIREMENTS.md), and [contributing](CONTRIBUTING.md). No paid service is required by design.
