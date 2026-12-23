# V5 source-grounded precision experiment

## Frozen plan

No new human-reviewed, rights-cleared training data is available. No
training is performed. Compare frozen V5 F (two-stage extraction with
schema constraints) against I, which adds one source-support instruction.
Use the same pinned base, adapter, NF4, greedy decoding, 160 identification
tokens and 320 extraction tokens. Retain the original excerpt and only
verbatim verified candidate spans. I uses the following additional instruction.

> For each proposed condition, check the field, operator, value and every
> qualifier against the original excerpt. Omit conditions that require
> unsupported assumptions about thresholds, roles, units or time windows.
> Preserve explicitly stated alternatives. If no supported checkable
> condition remains, set expression to null.

Evaluate I on the same 22 real development excerpts and compare with
saved F and A. Evaluate F and I on the same 46 synthetic test examples
as a regression check. Do not tune prompts after scoring. The original
scorer remains unchanged. Record strict JSON, schema errors, span agreement,
latency, token counts and CUDA memory. All examples have been inspected
previously or used for development and cannot establish independent quality.

GPU jobs run only through `scripts/monitor_gpu_job.py`. The monitor
uses a Windows kill-on-close job, checks telemetry every five seconds,
and stops on GPU temperature at least 85°C, RAM over 90%, free disk at
or below 35 GiB, telemetry failure or 2026-12-18 05:23 UTC. No automatic
retries are performed. The disk threshold reserves 5 GiB above 30 GiB.

## Results

| Real development metric | A | F | I | Initial target |
|---|---:|---:|---:|---:|
| Core F1 | 59.09% | 71.11% | 71.11% | 70% |
| Precision | 56.52% | 66.67% | 66.67% | 75% |
| Recall | 61.90% | 76.19% | 76.19% | 70% |
| Exact match | 27.27% | 31.82% | 27.27% | 35% |
| Schema validity | 77.27% | 100% | 100% | 95% |
| Field F1 | 72.73% | 80% | 80% | 80% |

I did not improve core precision or F1 over F. Exact match gained
`budg_ai` and lost `eurofound_b2` and `budg_ffc`. No schema-valid
cases changed. All 22 identification outputs matched F, with verified
spans in 15 cases. I had 16 true positives among 24 predicted and 21
reference core conditions. Mean latency was 4.594 seconds and peak
allocated CUDA memory was 2,306,130,432 bytes. Integration was withheld
because precision and exact match missed the minimum targets.

On 46 synthetic examples, F and I both scored 95.08% Core F1,
100% schema validity and 86.96% exact match. Their raw extraction
outputs matched on 40/46 and identification outputs matched on 46/46.
This regression is not an independent real test.

Monitor samples for I real peaked at 62°C and 89.1% system RAM.
F and I synthetic peaked at 61°C/82.7% RAM and 57°C/84.7% RAM.
No monitor stop was triggered. Sampling every five seconds can miss
short peaks. The monitor passed a Windows job-close test and a
suspended-process self-test.

## PDF and TenderGrowth diagnostics

The English QA diagnostic used five hash-verified PDFs and document-scoped
page BM25 with the 3B base and application answer guard. Gold pages were
retrieved for D04, D05, D08 and D11. D02 missed its gold page and
abstained. The four supported outputs cited the gold page, with an
additional source page for D05. This is a bounded diagnostic and does
not establish end-to-end QA accuracy.

The read-only TenderGrowth check used five archived reviewed excerpts
from five PDFs and hypothetical facts. Three excerpts matched the
recorded page under strict normalized comparison. The EUSPA and EACEA
excerpts did not match and were skipped. The three baseline opportunities
remained unknown with missing facts. This compares examined criteria
only and cannot establish complete eligibility.

## Evidence

Under `%LOCALAPPDATA%/TenderAI-v5`, see `precision-I-real`,
`precision-F-synth`, `precision-I-synth`, their monitor JSONL files,
`overnight-qa.json`, `overnight-qa-monitor.jsonl` and
`overnight-growth.json`. Raw evidence remains outside Git.
The data review found zero new rights-cleared human-approved examples.
No training, default change or application integration was performed.
