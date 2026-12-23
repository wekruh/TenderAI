# V7 F evaluation

The frozen F procedure was applied to V7-A and V7-B with Qwen3-4B,
NF4 double quantization, greedy decoding and the non-thinking chat template.
Identification used 160 tokens and constrained extraction used 320. V7-B
continued from V7-A. No real documents were used for training.

## Real development excerpts

| Metric | V5 F | V7-A F | V7-B F |
|---|---:|---:|---:|
| Core F1 | 71.11% | 71.43% | 63.83% |
| Precision | 66.67% | 71.43% | 57.69% |
| Recall | 76.19% | 71.43% | 71.43% |
| Exact match | 31.82% | 31.82% | 22.73% |
| Schema / JSON | 100% | 100% | 100% |
| Field F1 | 80% | 85.71% | 76.60% |
| Mandatory | 86.36% | 95.45% | 90.91% |
| Logic shape | 72.73% | 72.73% | 63.64% |
| Mean seconds per excerpt | 4.641 | 5.045 | 5.447 |

V7-A gained three exact cases and lost three versus V5. V7-B gained
zero and lost two versus V7-A. The 22 excerpts have been used in development
and cannot establish independent generalization. The model and training
distribution both changed between V5 and V7-A.

## Synthetic tests

| Metric | V5 F | V7-A F | V7-B F |
|---|---:|---:|---:|
| Core F1, 46 cases | 95.08% | 92.06% | 90.62% |
| Exact match | 86.96% | 76.09% | 67.39% |
| Schema / JSON | 100% | 100% | 100% |
| Field F1 | 95.08% | 92.06% | 90.62% |
| Mandatory | 100% | 100% | 93.48% |
| Logic shape | 86.96% | 78.26% | 76.09% |

V7-B gained zero and lost four exact cases versus V7-A.

The separately authored 48-case synthetic diagnostic gave V7-A 72.41% Core F1
and 45.83% exact, and V7-B 82.46% Core F1 and 52.08% exact. Both had 100%
schema and JSON validity. V7-B gained ten and lost seven exact cases.
This diagnostic is synthetic and narrow, and was never used for training or
checkpoint selection.

Mean synthetic test latency was 5.570 seconds for V7-A and 5.617 seconds for
V7-B. Diagnostic latency was 4.967 and 4.878 seconds respectively. Timings
include both inference stages. All F outputs were complete JSON objects.

## Decision

Keep V5 F as the current application candidate. V7-A's 0.32 percentage point
real Core F1 gain comes with lower recall and synthetic performance. V7-B
improved the diagnostic and regressed on the real development set. Neither
result warrants replacing the current model. The source guard also reduced
V7-A real F1 from 71.43% to 70.27% and recall from 71.43% to 61.90%.
Retain its warnings for investigation.

All GPU evaluations exited successfully under the fail-closed monitor.
Sampled evaluation peaks were 66°C, 3,800 MiB device memory and 74.7% system
RAM. Raw predictions and paired reports remain local in the V7-A and V7-B
output directories. The paired comparison script recomputes scores and checks
reference equality. No new independent real test was available.
