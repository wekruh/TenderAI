# TenderAI

TenderAI is an academic prototype that helps software SMEs inspect public tenders and explore hypothetical investments against **examined historical requirements**. TenderGrowth does not establish legal eligibility or predict contract wins. This is a work in progress: [project status](docs/PROJECT_STATUS.md), [known issues](docs/KNOWN_ISSUES.md), [roadmap](ROADMAP.md).

## Demo

For the live demo setup, Flow walkthrough, and troubleshooting, see [Demo instructions](docs/DEMO.md). To install the Windows demo on a new PC, see [Teammate setup](docs/TEAMMATE_SETUP.md) (also in Turkish at the end).

## Windows V5 / F extraction

The optional V5 + F extractor uses Qwen2.5-3B-Instruct and a locally supplied
V5 adapter, CUDA, bitsandbytes and xgrammar. See the [Windows setup and
verification guide](docs/DEMO.md#windows-v5--f-extraction) for the pinned base
revision and configuration. Model weights and source PDFs are not committed.
The default app settings remain available without the V5 adapter.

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

For a demonstration with labelled fine-tuning excerpts in the requirements view and TenderGrowth, run `python scripts/bootstrap.py --with-draft-requirements` or `python scripts/import_draft_requirements.py` after bootstrap. These records remain marked `machine_extracted` (AI drafts, not human reviewed) and come from the real fine-tuning test set, including one excerpt excluded from its scoring set. **Do not use these imported rows for training.** See [data access notes](docs/DATA_ACCESS.md).

Answer generation and fine-tuned requirement extraction run on Windows, Linux and macOS (CPU or CUDA) with `python -m pip install -r requirements-model.txt`; the first use downloads Qwen2.5-1.5B-Instruct (~3 GB). Put the fine-tuned adapter in `models/tenderai-adapter/` ([finetune/README.md](finetune/README.md)). Fine-tuning itself runs on a Kaggle T4 notebook.

For the Colab V3 extraction adapter, place its configuration and weights in
`models/tenderai-v3/` and select **Colab V3** under the extraction page's
model settings. The loader requires the locally cached Qwen revision
`989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Populate it with
`python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-1.5B-Instruct', revision='989aa7980e4cf806f80c7fef2b1adb7bc71aa306')"`
if needed. The default adapter and `TENDERAI_ADAPTER` remain available under
the default setting.
Select **MPS** under model device to use the Apple GPU. An unavailable device
stops loading with an error. MPS uses float32 weights and requires sufficient
unified memory.

**Experiments.** No local setup needed: `scripts/kaggle_run2.ipynb` runs the RAG comparisons (incl. the procedure scope filter) and the fine-tuning comparison (base, few-shot, QLoRA v2) in one Kaggle GPU session (upload the zip from `python scripts/package_kaggle_run.py` as a dataset, Internet on, Save & Run All); results land in `results/run2/`. The run-1 notebooks `scripts/kaggle_rag_experiments.ipynb` and `finetune/kaggle_finetune.ipynb` remain for reference. Locally: `python scripts/validate_eval.py` checks the evaluation set; `python scripts/run_rag_experiments.py [--generate]` runs the chunking, advanced-RAG, reranking and prompt comparisons and writes `results/rag/summary.md`. **Live TED API:** the *Notices* page has a live search (CPV codes, date range) that can save notices to the database.

**TenderGrowth comparisons.** On *Company and scenario*, save a company profile and hypothetical investments, select one or more investments, then compare the baseline, each investment alone and all selected investments together against locally stored requirements. Opportunities are unique by procedure and lot; missing facts or source evidence remain unknown, and only an opportunity whose every examined criterion is satisfied is counted as such. The page retains document/page and review status. Results cover only available reviewed or extracted requirements, do not establish complete eligibility or predict winning, and do not imply investment return.

## Submission review

The [six-page report](output/pdf/TenderAI-submission-report.pdf) is a review draft.
The editable source is [docs/SUBMISSION_REPORT.md](docs/SUBMISSION_REPORT.md).
To rebuild it, install `requirements-report.txt` and run
`python scripts/build_submission_report.py`. The
[readiness inventory](docs/validation/READINESS-2026-12-16.md) records remaining
independent checks and approval requirements.

## Work together

Read [AGENTS.md](AGENTS.md), [onboarding](docs/AI_ONBOARDING.md), [team quickstart](docs/CONTRIBUTOR_QUICKSTART.md) and [contributing](CONTRIBUTING.md). Pick an unassigned [issue](https://github.com/wekruh/TenderAI/issues), check its dependencies, work on a task branch and request review through a pull request. Never mark machine-extracted requirements as human-reviewed. Tests and CI do not establish assignment completion; see [assignment requirements](docs/ASSIGNMENT_REQUIREMENTS.md), [RAG plan](docs/RAG_PIPELINE.md) and [evaluation plan](docs/EVALUATION_PLAN.md).
