# V6-A evaluation

## Method

The frozen V6-A adapter was evaluated with the same F inference method
as V5. Both used the pinned Qwen 3B base, NF4 double quantization,
greedy decoding, 160 identification tokens and 320 extraction tokens.
The original scorer and schema constraint were unchanged. The real set
contains 22 previously inspected development excerpts. The synthetic
regression contains the same 46 historical test examples.

| Real development metric | V5 F | V6-A F |
|---|---:|---:|
| Core F1 | 71.11% | 60.00% |
| Core precision | 66.67% | 63.16% |
| Core recall | 76.19% | 57.14% |
| Exact match | 31.82% | 22.73% |
| Schema validity | 100% | 95.45% |
| Field F1 | 80% | 65% |
| Mandatory accuracy | 86.36% | 77.27% |
| Logic shape accuracy | 72.73% | 59.09% |
| Strict JSON objects | 22/22 | 21/22 |
| Mean seconds | 4.641 | 4.568 |

V6 gained exact match on `hpc_min_req` and lost it on
`eurofound_b2`, `ec_guarantee` and `budg_ffc`. It lost schema
validity on `hpc_p2`, where generation reached the token limit during
a numeric value. Identification supplied verified spans on 10/22
cases for V6 and 15/22 for V5. Schema constraints cannot prevent
truncation or establish factual support.

| Synthetic regression | V5 F | V6-A F |
|---|---:|---:|
| Core F1 | 95.08% | 95.08% |
| Exact match | 86.96% | 73.91% |
| Schema validity | 100% | 100% |
| Field F1 | 95.08% | 95.08% |
| Strict JSON objects | 46/46 | 46/46 |

V6 lost six synthetic exact matches and gained none. Results are
exploratory and do not establish independent real-world performance.
Retain V5 F as the stronger development candidate. No application
default or integration was changed.

## Resources and evidence

V6 real and synthetic runs completed under the fail-closed monitor.
Peak PyTorch allocated memory was 2,288,785,408 and 2,281,991,680
bytes respectively. Peak reserved memory was 3,703,570,432 bytes.
The monitor sampled 3,857 MiB whole-device use in both runs,
with maximum temperatures of 59°C and 62°C and RAM usage of
79.3% and 81.5%. Five-second sampling can miss short peaks.

Local evidence under `%LOCALAPPDATA%/TenderAI-v5` includes
`v6-F-real`, `v6-F-synth`, their monitor JSONL logs and
`v6-real-comparison.json` and `v6-synth-comparison.json`.
Use `scripts/compare_v6_f.py` to rescore matched predictions and
inspect paired transitions. Raw predictions remain outside Git.

The final Windows regression ran 293 tests, with 287 passed and six
skipped. Task validation reported 38 tasks, 14 requirements and zero errors.
