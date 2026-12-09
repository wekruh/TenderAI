# Generative fine-tuning (FT-001 – FT-003)

**Task.** Turn one tender excerpt into structured requirement JSON: `type`, `scope` (company/staff/product/consortium/contract/unknown), `mandatory` and a checkable `expression` in the decision-engine grammar (`and`/`or`, `ge`/`gt`/`le`/`lt`/`eq`/`contains`) with a controlled field vocabulary; `null` when no checkable condition is stated. Schema and prompt: [`schema.py`](schema.py). The model only *suggests* structure for human review; eligibility is still decided by the deterministic engine.

**Model and method.** `Qwen/Qwen2.5-1.5B-Instruct`, QLoRA (4-bit NF4, LoRA r=16, α=32, dropout 0.05 on all attention and MLP projections), 2 epochs, lr 2e-4 cosine, effective batch 16, loss on the JSON answer only. Chosen because it is open-weight, multilingual (English and Turkish excerpts), fits a free Kaggle T4, and the 1.5B size keeps local inference feasible for the demo.

## Data

| File | Origin | Examples | Use |
|---|---|---:|---|
| `data/finetune/train.jsonl` | synthetic (templates + handwritten) | 862 | training |
| `data/finetune/valid.jsonl` | synthetic, **unseen templates** | 94 | validation loss |
| `data/finetune/test_synthetic.jsonl` | synthetic, **unseen templates** | 148 | held-out test (wording generalisation) |
| `data/finetune/test_real.jsonl` | **real tender excerpts** | 5 (draft labels) | headline base vs fine-tuned test |

`generate_synthetic.py` (seed 7) has 27 requirement families with 3–10 phrasings each, in English and Turkish, with realistic money formats (`EUR 650,000`, `€1.2M`, `5.000.000 TL`), list prefixes, PDF line breaks, alternatives (OR), cumulative conditions (AND), optional/preferred wording, vague requirements without numbers (→ `null`), non-requirements, award criteria and one prompt-injection example. Templates are assigned to exactly one split, so validation and synthetic-test scores measure unseen wording. Synthetic data is never used as evidence about a real tender.

The real test set is too small: friend/teammate extraction of 30–50 more real excerpts from the PDFs (different procedures, including Turkish ITO text) into `data/finetune/test_real_extra.jsonl` is the next data step; run `python finetune/real_test.py` to rebuild. Labels must be verified by a named team member.

## Run on Kaggle

1. `python finetune/package_kaggle.py` → upload `tenderai_finetune_kaggle.zip` as a new Kaggle **Dataset** (name it `tenderai-finetune`).
2. Create a notebook from [`kaggle_finetune.ipynb`](kaggle_finetune.ipynb) (File → Import notebook), Settings: **GPU T4 x2**, **Internet on**; Add Input → the dataset.
3. Run All (≈30–60 min). Download `tenderai_ft_results.zip` from the Output panel: `adapter/` (LoRA weights, do not commit) and `results/` (metrics, predictions, comparison table, loss curve, run info — commit under `results/finetune/`).

`python finetune/rescore.py results/finetune` re-scores saved predictions without a GPU after a metric change or a documented label correction.

Locally with a CUDA GPU the same commands work: `evaluate.py --tag base`, `train.py`, `evaluate.py --tag finetuned --adapter outputs/adapter`, `compare.py results/finetune`.

## Metrics

JSON validity, schema validity, type/scope/mandatory accuracy, null decision, AND/OR structure, field F1, core condition F1 (field + operator + value), condition precision/recall/F1 (field + operator + value + attributes) and exact match ([`metrics.py`](metrics.py)), plus seconds per example. Base and fine-tuned runs use identical prompts, quantisation and greedy decoding.

## Verification so far (2026-12-08)

- Unit tests for schema, metrics and data generation run in CI.
- `train.py`, `evaluate.py` and `compare.py` were run end-to-end on CPU with a tiny randomly initialised Qwen2 model (`--cpu-smoke`, transformers 4.57.6 and 5.27.0, peft 0.22.0): loss logging, prompt masking (only the JSON answer is supervised), adapter save/load and scoring work. This says nothing about model quality.
- **Run 1 on Kaggle T4 (2026-12-09):** QLoRA trained in 20 min; fine-tuned vs base improves schema validity 0.35 → 0.97 and core condition F1 0.04 → 0.84 on unseen synthetic templates, exact match 0.0 → 0.4 on 5 real excerpts. Details, error analysis and limitations: [`results/finetune/README.md`](../results/finetune/README.md).
