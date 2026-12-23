# V6 checkpoint comparison — 2026-12-18

The same F inference method, pinned Qwen 2.5 3B NF4, greedy decoding
and 22 real development excerpts were used for all checkpoints. The
existing V5 F predictions provide the baseline. No training occurred.

| Adapter | Core F1 | Precision | Recall | Exact | Schema | Field F1 |
|---|---:|---:|---:|---:|---:|---:|
| V5 F | 71.11% | 66.67% | 76.19% | 31.82% | 100% | 80% |
| V6 275 | 60% | 63.16% | 57.14% | 22.73% | 95.45% | 65% |
| V6 600 | 60.87% | 56% | 66.67% | 31.82% | 100% | 69.57% |
| V6 624 | 60.87% | 56% | 66.67% | 31.82% | 100% | 69.57% |

The saved V6 best-loss checkpoint 275 reproduced the prior V6 scores.
600 and 624 generated identical raw extraction and identification
outputs on all 22 cases. Their 14 matched core conditions out of 25
predicted and 21 reference conditions remain below V5's 16 matches.
275 matched 12 of 19 predicted conditions.

## Stage observations

V5 produced verified verbatim candidate spans on 15/22 cases, versus
10/22 for each V6 checkpoint. Comparing V5 and 275, verified span lists
changed in 12 cases. A missing span does not prove that the extraction
stage failed because it also sees the full excerpt. Both stages use the
same adapter, so these observations cannot isolate the cause. A future
crossed-stage experiment could hold identification fixed.

275 lost core matches in hpc_p2, hpc_sv1 and ec_patch relative to V5.
600/624 lost core matches in hpc_p2 and hpc_sv1. Both gained exact
matches in ec_patch and hpc_min_req and lost ec_guarantee and budg_ffc
relative to V5. This small reused development set cannot establish
independent generalization.

## Decision and evidence

Retain V5 F as the preferred candidate. Later V6 checkpoints improve
schema and exact match over 275 but do not exceed V5 core F1.
No new training or integration was performed.

Each run used scripts/run_v5_inference_experiment.py with `--method F`,
the pinned local model and the respective checkpoint directory.
Predictions, settings, metrics and monitor logs are local under
`%LOCALAPPDATA%/TenderAI-v5/day-275`, `day-600`, `day-624` and
`day-<step>-monitor.jsonl`. The bounded monitor copy was local,
with the same temperature, RAM and disk protections and a refreshed
deadline. Outputs and model weights are excluded from Git.
