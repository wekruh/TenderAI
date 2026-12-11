# Fine-tuning results — run 1 (2026-12-09)

Base `Qwen/Qwen2.5-1.5B-Instruct` vs the same model with a QLoRA adapter trained on synthetic requirement-extraction data (`finetune/`). Both runs use the identical prompt, 4-bit NF4 weights and greedy decoding on Kaggle (Tesla T4). Raw outputs: `base/` and `finetuned/*_predictions.jsonl`; run details: `run_info.json`; loss log: `training_log.json`, `loss.png`.

**Status: preliminary.** The uncontaminated real test set has 4 excerpts and its labels are drafts that no team member has verified yet. The contaminated EuroHPC turnover excerpt was removed from the scored test set after it was found in review; its raw prediction row remains in both model files marked `excluded: true` and is omitted only from metric aggregation. Validation overlaps are reported as warnings because validation was used only for loss reporting, not model selection. Current metrics cover 4 scored real examples. Synthetic-test numbers measure generalisation to unseen *wording* of familiar requirement types, not to real tenders.

## Training

| | |
|---|---|
| Method | QLoRA: 4-bit NF4 + double quantisation, LoRA r=16, α=32, dropout 0.05, all attention + MLP projections |
| Data | Kaggle run used 862 synthetic train / 94 synthetic validation examples (sha256 in `run_info.json`); validation was used only for loss reporting, with no checkpoint selection |
| Schedule | 2 epochs, 108 steps, lr 2e-4 cosine, warmup 5 steps, effective batch 16, max 591 tokens |
| Loss | train 0.035, validation 0.0337 (0.0707 → 0.0456 → 0.0402 → 0.0356 → 0.0336 → 0.0337 at steps 20–108; no sign of overfitting) |
| Cost | 19.9 min training, 7.1 GB peak GPU memory, adapter 74 MB |
| Software | Python 3.13, torch 2.11 (CUDA 13.0), transformers 5.20.2, peft 0.22.0 |

## Results

Rescored with `python3 finetune/rescore.py results/finetune` after the 2026-12-11 contamination exclusion and invalid-JSON scoring fix; raw model outputs are preserved, and the excluded row is omitted from aggregation. Metrics are preliminary. The 167 v2 examples were written after seeing run-1 test errors, so any v2 score on `test_synthetic` is optimistic and must be reported as **tuned-on-test**.

### Real tender excerpts (n=4, draft labels; preliminary)

| Metric | Base | Fine-tuned | Δ |
|---|---:|---:|---:|
| JSON valid | 1.000 | 1.000 | +0.000 |
| Schema valid | 0.250 | 1.000 | +0.750 |
| Type accuracy | 0.750 | 1.000 | +0.250 |
| Scope accuracy | 0.000 | 1.000 | +1.000 |
| Mandatory accuracy | 1.000 | 1.000 | +0.000 |
| AND/OR structure | 1.000 | 1.000 | +0.000 |
| Field F1 | 0.600 | 1.000 | +0.400 |
| Core condition F1 (field+op+value) | 0.000 | 0.600 | +0.600 |
| Condition F1 (with qualifiers) | 0.000 | 0.200 | +0.200 |
| Exact match | 0.000 | 0.250 | +0.250 |
| Seconds / example | 2.00 | 2.68 | +0.68 |

### Synthetic test, unseen templates (n=148)

| Metric | Base | Fine-tuned | Δ |
|---|---:|---:|---:|
| JSON valid | 1.000 | 1.000 | +0.000 |
| Schema valid | 0.351 | 0.966 | +0.615 |
| Type accuracy | 0.507 | 0.932 | +0.426 |
| Scope accuracy | 0.257 | 0.946 | +0.689 |
| Mandatory accuracy | 0.655 | 0.872 | +0.216 |
| Null/condition decision | 0.865 | 0.953 | +0.088 |
| AND/OR structure | 0.737 | 0.885 | +0.149 |
| Field F1 | 0.432 | 0.917 | +0.485 |
| Core condition F1 (field+op+value) | 0.042 | 0.838 | +0.796 |
| Condition F1 (with qualifiers) | 0.000 | 0.686 | +0.686 |
| Exact match | 0.000 | 0.608 | +0.608 |
| Seconds / example | 1.16 | 1.46 | +0.30 |

## What changed after fine-tuning

- **Base model:** always produces JSON (inside ```json fences) but rarely follows the contract. It invents fields (`certification`, `equivalent`), writes money as text (`"EUR 650,000"`), uses `eq` for "at least"/"above", and pads conditions with empty attributes (`"currency": ""`). Its outputs cannot be passed to the decision engine.
- **Fine-tuned model:** schema-valid 97–100 % on the historical run, finds the right fields (field F1 0.92–1.00), maps "above" → `gt` and "at least" → `ge`, normalises `EUR 650,000` → `650000` + `EUR`. The previous exact match on the real EuroHPC turnover clause is excluded from the current real-set score because that excerpt was contaminated.

## Error analysis (fine-tuned; synthetic test scores are tuned-on-test)

1. **"or equivalent" is read as a second alternative.** All 7 synthetic `company_certification` cases and the real EUSPA ISO 27001 case fail the same way: `ISO X or equivalent` becomes `or(certifications = ISO X, certifications = "equivalent")` instead of one condition with `equivalent_accepted: true`. Cause: the template split put both phrasings that teach this pattern into the validation split, so training saw almost none. This is a gap in the data design.
2. **Alternatives are mistaken for optionality.** 17 of 19 `mandatory` errors are mandatory → optional, mostly on clauses with "alternatively", "either … or", "(a) … or (b)". The structure is extracted correctly but the clause is marked optional.
3. **Missing or invented qualifiers.** Conditions are often right without a qualifier: core condition F1 is 0.84 but 0.69 with qualifiers. Typically `domain` is dropped. On the real Eurofound excerpt the model added `role: data_engineer`, which the excerpt does not state.
4. **Small schema violations (5/148):** an invented `quality_score` field for award-criterion thresholds, `role` on a company-level condition, and `eq` instead of `contains` for certificates.
5. **Turkish is weaker:** exact match 0.41 on 29 Turkish excerpts vs 0.66 on 119 English ones.
6. **Award criteria** (14 cases): exact 0.14. The model often emits a threshold condition for scoring rules that the labels treat as `null`. The labelling rule for award criteria is debatable and needs a team decision.

## Label correction (applies equally to both models)

`eurofound_b2`: the first label carried `role: data_engineer`, taken from the surrounding Data Engineer profile on the page. The excerpt itself names no role, and the task rule is to label only what the excerpt states, so the role was removed on 2026-12-09. This lowers the fine-tuned model's score on that item, because the model predicted the role. No other label was changed.

## Next run (proposed)

- Stratify the template split by concept so every pattern (`equivalent_accepted`, alternatives that stay mandatory, Turkish money formats) has training templates; add more phrasings for these patterns. Keep the current synthetic test templates unchanged so run 1 and run 2 stay comparable, and report that the change was made after this error analysis.
- Before the next run, grow the real test set to 30–50 verified excerpts from several procedures (including the Turkish ITO document). Until then the real-data numbers are anecdotal.
- The adapter weights are not committed (74 MB). Keep `tenderai_ft_results.zip` from Kaggle (or a private model repository) for the demo.
