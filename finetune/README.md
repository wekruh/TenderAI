# Generative fine-tuning

## Current model: V5 (used in the Windows GPU demo)

| Item | Value |
|---|---|
| Base model | `Qwen/Qwen2.5-3B-Instruct`, chosen because it follows instructions, has open weights for research use and fits an 8 GB GPU in 4-bit |
| Method | QLoRA, 4-bit NF4 with double quantization; LoRA rank 16, alpha 32, dropout 0.05 |
| Data | Synthetic: 2,010 training and 46 validation examples. No real excerpt was used for training |
| Settings | learning rate 1e-4 (cosine), batch 1 with 8 accumulation steps, 2 epochs (502 steps), checkpoint 400 selected by validation loss |
| Training | 4,554.7 s on an RTX 4060 8 GB; training loss 0.0200, best validation loss 0.00132 |
| Script | [`train_v5.py`](train_v5.py); evidence: [training](../docs/validation/V5-WINDOWS-TRAINING-2026-12-17.md), [history](../results/v5/training_history.json) |
| Adapter | in the [demo release](https://github.com/wekruh/TenderAI/releases/tag/demo-assets-v1) |

Base and fine-tuned model on the same examples:

| Test | Core F1, base | Core F1, fine-tuned | With evidence step and enforced format | Source |
|---|---:|---:|---:|---|
| 22 real excerpts, examined during development | 19.35% | 59.09% | 71.11% | [V5 summary](../results/v5/summary.json) |
| 36 clauses from ten tender documents not used before | 15.8% | 81.2% | 77.1% | [held-out summary](../results/heldout/summary.json) |

The held-out clause labels were written by an AI assistant and checked by the team. Neither fine-tuned version extracted the weight in the six award-weight clauses. Both tests are small.

The rest of this file records the earlier Qwen2.5-1.5B-Instruct runs (FT-001 to FT-003) and data versions. It is kept as history.

# Earlier runs: Qwen2.5-1.5B-Instruct (FT-001 – FT-003)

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

### Training data v2 (prepared, not yet trained)

`synthetic_v2.py` → `train_v2.jsonl` (1029 = run-1 train 862 + 167 train-only examples) targets the run-1 gaps: "X or equivalent" as one condition with `equivalent_accepted`, alternatives that stay **mandatory**, Turkish turnover/project/certificate clauses, and award-criterion text (no invented fields). Valid and synthetic-test files are unchanged, so run 2 is directly comparable to run 1. These templates were written after the run-1 error analysis; report that. In the notebook set `TRAIN_FILE='train_v2.jsonl'`, `TAG='finetuned_v2'` (already the default).

**Award criteria rule:** price/quality weightings are not pass/fail requirements → `mandatory: optional`, `expression: null`. Minimum quality thresholds that exclude a tender ("below 60% not evaluated further") → `mandatory: mandatory`, `expression: null` (no company fact can satisfy them in advance).

## Run on Kaggle

1. `python finetune/package_kaggle.py` → upload `tenderai_finetune_kaggle.zip` as a new Kaggle **Dataset** (name it `tenderai-finetune`).
2. Create a notebook from [`kaggle_finetune.ipynb`](kaggle_finetune.ipynb) (File → Import notebook), Settings: **GPU T4 x2**, **Internet on**; Add Input → the dataset.
3. Run All (≈30–60 min). Download `tenderai_ft_results.zip` from the Output panel: `adapter/` (LoRA weights, do not commit) and `results/` (metrics, predictions, comparison table, loss curve, run info — commit under `results/finetune/`).

`python finetune/rescore.py results/finetune` re-scores saved predictions without a GPU after a metric change or a documented label correction.

Locally with a CUDA GPU the same commands work: `evaluate.py --tag base`, `train.py`, `evaluate.py --tag finetuned --adapter outputs/adapter`, `compare.py results/finetune`.

## Use in the app (FT-003)

1. Unzip `tenderai_ft_results.zip` and copy its `adapter/` folder to `models/tenderai-adapter/` (ignored by git), or set `TENDERAI_ADAPTER` to its path.
2. `pip install -r requirements-model.txt` (CPU is enough; the first run downloads the ~3 GB base model and needs ~7 GB free RAM).
3. `streamlit run app/main.py` → **Şart çıkarma (fine-tuned)**: pick a real excerpt or paste one, compare fine-tuned vs base side by side (same weights, adapter switched off), enter the company facts the requirement needs, and get a provisional `satisfied` / `not_satisfied` / `unknown` from the deterministic engine. Missing facts stay `unknown`; nothing is stored as human-verified.

The adapter was trained on a 4-bit base; in the app it is applied to the fp32 (CPU) or fp16 (GPU) base. Outputs can differ slightly from the Kaggle evaluation.

## Metrics

JSON validity, schema validity, type/scope/mandatory accuracy, null decision, AND/OR structure, field F1, core condition F1 (field + operator + value), condition precision/recall/F1 (field + operator + value + attributes) and exact match ([`metrics.py`](metrics.py)), plus seconds per example. Base and fine-tuned runs use identical prompts, quantisation and greedy decoding.

## Verification so far (2026-12-08)

- Unit tests for schema, metrics and data generation run in CI.
- `train.py`, `evaluate.py` and `compare.py` were run end-to-end on CPU with a tiny randomly initialised Qwen2 model (`--cpu-smoke`, transformers 4.57.6 and 5.27.0, peft 0.22.0): loss logging, prompt masking (only the JSON answer is supervised), adapter save/load and scoring work. This says nothing about model quality.
- **Run 1 on Kaggle T4 (2026-12-09):** QLoRA trained in 20 min; fine-tuned vs base improves schema validity 0.35 → 0.97 and core condition F1 0.04 → 0.84 on unseen synthetic templates, exact match 0.0 → 0.4 on 5 real excerpts. Details, error analysis and limitations: [`results/finetune/README.md`](../results/finetune/README.md).

## English synthetic v3

`synthetic_v3.py` retains the English portion of the historical v2 training
corpus and adds English examples for mandatory alternatives, equivalent certificates, cumulative
staffing, time windows and several kinds of non-checkable or optional clauses.
The inherited v2 corpus contains Turkish and mixed-language examples. The v3
builder excludes 121 rows with Turkish characters or known Turkish words,
including English sentences with Turkish currency wording. Historical files
remain unchanged. New validation and
synthetic-test phrasings are authored separately from the new training
phrasings. The same families occur in each split, so these sets measure
wording generalisation within known families. They do not establish
performance on unseen procedures or real tenders.

The checked-in v3 set contains 1,046 training, 46 validation and 46 synthetic
test examples. Generate into a new directory with
`python -m finetune.synthetic_v3 --out /path/to/new-directory`. Tests verify
schema validity, exact-input and new-template separation, reproducibility and
the absence of eight-word shingles shared with the current real test set.
This lexical check cannot rule out semantic overlap. The real test labels
remain excluded from training. Historical v2 results in `results/run2` are
unchanged and cannot be attributed to v3.

For a full CUDA run on a machine with the required dependencies, use a new
output directory with
`python finetune/train.py --data data/finetune/v3 --train-file train.jsonl --output outputs/adapter_v3`.
Evaluate on a separately frozen, human-reviewed real split before making
quality claims. Do not select settings using that split.

### Offline Apple MPS continuation smoke

`python -m finetune.train_mps_smoke --base /local/model/snapshot --adapter /local/peft/adapter --out /new/output/path`
uses only local files and writes a separate adapter. It defaults to one
continuation step and compares the original and continued adapters on two
synthetic test examples. `--steps` accepts 1–4. This is a pipeline smoke
experiment and its small test cannot establish an improvement.

On the 16 GB Apple Silicon machine, the first real-model attempt loaded the
cached model and adapter and completed the initial generation stage. It was
interrupted during backpropagation while other local workloads were running
and swap usage was high. No completed real-model training step, saved
continued adapter or before/after comparison is claimed. The revised command
saves baseline results before training and defaults to one step. It rejects
non-finite losses or gradient norms before updating the adapter. Run it only
when sufficient memory is available.

A separate offline CPU smoke test used a randomly initialized tiny Qwen2 model
with PEFT LoRA. One step completed with loss 4.8230 and changed all four
trainable tensors. This verifies the shared training step only. Historical
v2 real-set core F1 was 0.5455 and full-condition F1 0.2273 on 22 examples.
No v3 real-set quality result is available.
