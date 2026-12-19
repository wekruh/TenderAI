# Bounded V10 QA pilot

V10 is an isolated experiment for the direct grounded QA draft. It leaves the
V5 adapter, C+ application path and defaults unchanged. Training starts from the
pinned local sharded Qwen2.5-3B base with a new LoRA adapter. The launcher has
no full-training mode.

## Data contract

Keep the data and outputs outside Git. Provide `train.jsonl` with 100–200 rows,
`valid.jsonl` with 1–50 rows, and `audit.json`. Each row contains `id`,
`question`, `answer`, `evidence_quote`, `document`, `procedure`, `page`,
`sha256`, `source_url`, `license`, `answerable` and `review_status`. Page numbers
are physical, one-based PDF pages. Preserve `lot` and `version` when available.
Use `unreviewed` or `machine_verified` for machine-checked records. Neither
status constitutes human approval.

`audit.json` contains a `sources` mapping keyed by PDF SHA-256. Each entry
contains `file`, `source_url`, `license` and `permission` set to `permitted`
only after the independent source and permission audit. It also contains
`excluded_procedures` covering reserved and previously evaluated procedures.
The training and validation procedures must be disjoint. The launcher requires
an independently approved hash manifest with keys `train.jsonl`, `valid.jsonl`
and `audit.json` and their SHA-256 values. Its own SHA-256 must be supplied at
launch. A permission field alone does not establish permission.

The data checker reads each local PDF, checks its hash and physical page, and
requires each positive quotation to occur in the focused context and pass the
same draft validator used at inference. Negative targets contain an empty
answer and excerpts. The model sees the direct-draft system prompt and a
focused source page. This differs from a multi-page retrieval context, so
held-out end-to-end evaluation remains necessary. Tokenization rejects
overlength examples without silently dropping them. Only completion tokens
contribute to training loss.

## Execution

First use `python -m finetune.train_v10 --check-only` with `--data`, `--hashes`,
`--base`, `--output` and `--mode` to validate data on CPU. The output path must
be new and outside the repository. This does not load the model.

After the data audit and explicit authorization, run
`python scripts/run_v10_pilot.py` with `--data`, `--hashes`,
`--hashes-sha256`, `--base`, `--output`, `--mode smoke` and
`--authorize-training`. The Windows job monitor stops on missing telemetry,
RAM at 90%, GPU temperature at 85°C, disk at or below 35 GiB, or the time limit.
The two-step smoke uses the longest tokenized training and validation rows to
check peak memory, finite losses, gradients and changed saved LoRA B
weights. The pilot requires a successful matching smoke via `--smoke-result`.
Run it separately with `--mode pilot` and a new output path only after approval.

The pilot uses BF16 NF4, batch size 1, accumulation 4, a 1,536-token limit,
rank 8 on query/value projections and at most one epoch. Gradient checkpointing
is enabled. The launcher sets the CUDA allocator split and garbage-collection
thresholds for its child process only. It has a 45-minute
monitor limit. No checkpoints are written during training. The final adapter,
specification, loss log and hashes remain in the external output directory.

To reduce memory, the pilot projects logits only for supervised completion
positions and computes the equivalent shifted cross-entropy. Evaluation declares
the label field explicitly and returns only the loss. A CPU test compares the
loss and gradients against the full Qwen forward pass.

## Evaluation

`finetune.qa_v10_inference.load_v10(base_path, adapter_path)` loads one model
and returns sequential base and tuned views. Pass each view to
`core.generation.experimental_verify.generate_b` and `verify_b`. Do not call
the views concurrently. The underlying base model is available as
`base_view.model` for the unchanged C+ control. Evaluate both against identical
retrieval results on procedure-disjoint data and the regression sets. Keep
complete, partial, wrong and abstained counts with source-page checks.
