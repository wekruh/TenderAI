# TenderAI

TenderAI is an academic prototype that helps software SMEs inspect public tenders and explore hypothetical investments against **examined historical requirements**. TenderGrowth does not establish legal eligibility or predict contract wins. This is a work in progress: [project status](docs/PROJECT_STATUS.md), [known issues](docs/KNOWN_ISSUES.md), [roadmap](ROADMAP.md).

## Team setup

After accepting the GitHub invitation, clone the private repository and use Python 3.12:

```bash
git clone https://github.com/wekruh/TenderAI.git
cd TenderAI
python -m venv .venv
```

Activate it with `source .venv/bin/activate` on macOS/Linux, or `.venv\Scripts\Activate.ps1` in Windows PowerShell. On macOS, use `python3` if `python` is unavailable. Then:

```bash
python -m pip install -r requirements.txt
python scripts/bootstrap.py
python -m unittest discover -s tests -v
streamlit run app/main.py
```

Bootstrap downloads nine public source PDFs, checks their recorded hashes, builds a local review queue/database and indexes two chunk sets. It downloads embedding models and takes time and disk space. It preserves existing data and stops if a source changes; see [data setup and limitations](docs/DATA_ACCESS.md). Source documents and personal company/review data stay outside Git, so collaborators' review decisions are **not automatically shared**. The review screen exports and imports trusted CSV/JSONL files without overwriting conflicting local decisions; see [team data exchange](docs/DATA_ACCESS.md).

Apple Silicon users who want experimental local generation can install `python -m pip install mlx-lm`; the Qwen model downloads when generation is first requested. Windows users can use the review, database and search prototype; CUDA-based generation and training have not been verified. See the [Windows training guide](verification_phase2/WINDOWS_GPU_TRAINING_GUIDE.md).

## Work together

Read [AGENTS.md](AGENTS.md), [onboarding](docs/AI_ONBOARDING.md), [team quickstart](docs/CONTRIBUTOR_QUICKSTART.md) and [contributing](CONTRIBUTING.md). Pick an unassigned [issue](https://github.com/wekruh/TenderAI/issues), check its dependencies, work on a task branch and request review through a pull request. Never mark machine-extracted requirements as human-reviewed. Tests and CI do not establish assignment completion; see [assignment requirements](docs/ASSIGNMENT_REQUIREMENTS.md), [RAG plan](docs/RAG_PIPELINE.md) and [evaluation plan](docs/EVALUATION_PLAN.md).
