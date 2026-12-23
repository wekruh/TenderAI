# Fine-tuning: matched real development comparison

The archived `%LOCALAPPDATA%/TenderAI-v5/real-eval` run compares the
same Qwen2.5-3B-Instruct model with the adapter disabled and enabled.
Both outputs were generated for the same 22 excerpts, with greedy decoding,
seed 42, CUDA NF4 double quantization, and a 320-token limit. This is the
single-stage extraction comparison, before the later two-stage F method.

| Metric | Base | V5 adapter |
|---|---:|---:|
| Core F1 | 19.35% | 59.09% |
| Precision | 14.63% | 56.52% |
| Recall | 28.57% | 61.90% |
| Exact match | 0% | 27.27% |
| Schema validity | 27.27% | 77.27% |
| Field F1 | 32.26% | 72.73% |

The Core F1 difference is 39.74 percentage points. This small, repeatedly
inspected development set is unsuitable for an independent generalization
claim. The V5 two-stage F score of 71.11% is a separate experiment and should
not be attributed solely to fine-tuning.

Settings, raw paired predictions, aggregate scores and memory evidence are
in the local run directory. The dataset hash recorded in settings is
`a09c1b8a223e1130aad7dde9162b9830df539d36ed6243d92e354cffe82e5a49`.
The evaluator is `scripts/evaluate_real_extraction_v5.py`. Use the pinned
local base snapshot and adapter with `--device cuda --four-bit`, and a new
output directory. See the script's CLI help for required paths.
