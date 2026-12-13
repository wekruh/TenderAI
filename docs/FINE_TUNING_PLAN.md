# Generative fine-tuning plan

## Objective and current evidence

Adapt a pretrained generative model to turn a source excerpt into structured requirement JSON while distinguishing company, product and staff targets, mandatory/optional status, alternatives and unknown values. `verification_phase2/FINE_TUNING_REPORT.md` records an actual Qwen2.5 1.5B 4-bit MLX/LoRA smoke run: ten steps on two training examples, with two validation examples and one held-out example from separate procedures. It shows the tool ran, not that quality improved or the assignment is complete. The local adapter is excluded from Git. Windows RTX 4060 execution has not been tested; `verification_phase2/WINDOWS_GPU_TRAINING_GUIDE.md` and `verification_phase2/code/windows_train.py` are an unverified starting point.

## Current implementation (2026-12-08)

The working pipeline is in [`finetune/`](../finetune/README.md): synthetic training data from 27 requirement families with template-disjoint validation/test splits, a small real held-out set (22 human-verified labels), QLoRA training for Qwen2.5-1.5B-Instruct on a Kaggle T4, base vs 6-shot vs fine-tuned evaluation with field-level metrics and a Kaggle notebook. Results of the two Kaggle runs are in `results/finetune/` (run 1) and `results/run2/` (run 2). Training data is synthetic by decision (see DECISION_LOG); the headline comparison must use real excerpts.

## Data and experiment gates

1. Human-review source clauses and labels; preserve page, procedure, version, reviewer, uncertain values and exact AND/OR alternatives. Keep synthetic examples clearly marked and never use them as real tender evidence.
2. Group by procedure and revisions; detect duplicate/near-duplicate leakage across training, validation and test. Freeze the untouched held-out split before model selection. Review task ownership before using `scripts/export_training.py`.
3. Record base model revision, data hashes, example counts and source types, split method, hyperparameters, hardware, software, training/validation loss, runtime and peak memory. Save code and adapter in an appropriately accessible location; do not commit model weights or private records.
4. Run base and adapted models with the same held-out inputs and generation settings. Report JSON validity, field-level metrics, requirement extraction quality and representative successes/failures. An improvement is not guaranteed or required; evidence and honesty are required.
5. Load the final adapter in the working application and verify it against the same interface. MLX adapters must not be assumed compatible with CUDA/PEFT. Keep source validation and deterministic decisions outside the model.

The final academic evidence and phase gate are tracked by `FT-001` through `FT-003`, `VAL-PHASE-05` and `VAL-FINAL`. No final training dataset or application-integrated final adapter has been validated.
