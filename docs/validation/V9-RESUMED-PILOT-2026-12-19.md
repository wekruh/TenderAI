# Resumed V9 pilot

The user authorized resuming the bounded BF16 pilot. The same frozen 64
training rows, 46 validation rows, V5 parent and learning rate were used.
The monitored run completed 64 optimizer steps with finite train loss
.49639 and validation loss .00165. The adapter changed 29,933,528 elements
with L2 delta .46538. Its SHA-256 is
`5aeb407a0abdc5f3bf5d7fa8797c7f8af437909292c42b79dce5e14e2a1bd7d8`.

## Paired F evaluation

| Metric | V5 real | V9 real | V5 synthetic | V9 synthetic |
|---|---:|---:|---:|---:|
| Cases | 22 | 22 | 46 | 46 |
| Schema validity | 100% | 100% | 100% | 100% |
| Exact | 31.82% | 27.27% | 86.96% | 84.78% |
| Core precision | 66.67% | 66.67% | 100% | 100% |
| Core recall | 76.19% | 66.67% | 90.62% | 90.62% |
| Core F1 | 71.11% | 66.67% | 95.08% | 95.08% |
| Atom F1 | 44.44% | 38.10% | 85.25% | 85.25% |

The real comparison had zero exact gains and one loss, ec_guarantee.
The synthetic comparison had zero exact gains and one loss, synthetic-019.
The real core F1 falls below the 72.73% historical V5/V7 fallback gate.
Exact also falls below 36.36%. Full training is not justified by this pilot.

The F runs used the same frozen inputs, reference labels, greedy decoding and
prompt settings. The real cases are reused development data. The synthetic
validation loss measures the generic extraction task and does not establish
multitask transfer. No reserved evaluation was scored.

## Safety and evidence

Fresh fail-closed monitoring recorded a maximum sampled GPU temperature of
65°C, system RAM of 71.7% and minimum disk free of 100 GiB across training
and evaluation. No monitor stop occurred. No other process was changed.
Local specifications, adapter, telemetry, predictions and paired reports are
under `%LOCALAPPDATA%/TenderAI-v9-resume`.

The completed pilot provides a negative result for this training recipe.
Keep the V5 default. Further training needs a new hypothesis and separate
authorization.
