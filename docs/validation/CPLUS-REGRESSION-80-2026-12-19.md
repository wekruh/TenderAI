# C+ regression on 80 English questions

The frozen C+ fallback module at `8e91544` was compared with the saved C
outputs for the previous 50-question comparison and 30-question evaluation.
The original model, adapter, retrieval settings and index were unchanged.
The module SHA-256 is
`402e97e6f0dfa518db34c891ca92158ef97afae56f55bf1c6b1b4a2183fd85ff`.

## Strict source grades

| Method | Complete | Partial | Wrong | Abstained |
|---|---:|---:|---:|---:|
| C | 55 | 10 | 1 | 14 |
| C+ | 63 | 11 | 1 | 5 |

Both graders agreed that eight previous abstentions became complete and one
became partial. The partial answer on blind-13 omitted the MS Excel detail.
Five remained abstentions. All 66 previously accepted answers were retained
unchanged. The original wrong answer remains. The gate of no lost complete
answers, no added wrong answers and fewer abstentions passed on this set.

## Replay scope

The run reused the 66 accepted C outputs. For the 14 abstentions, it reran
retrieval and the new fallback, confirming the retrieved page lists matched
the prior outputs. C abstains only when both A and B fail its acceptance
check, so the replay supplied rejected A/B flags to C+. It did not regenerate
A or B. The new fallback produced nine source windows. This replay tests the
changed path over previously inspected questions and provides no independent
estimate of generalization.

## Evidence

The monitored job exited successfully. Seven samples recorded a maximum of
70.8% RAM, 40°C GPU and 3,753 MiB VRAM, with at least 96,123,383,808 bytes
free on disk. The base files, adapter and source hashes were verified. Code
and original index hashes matched before and after. No model training or
application-default changes occurred.

CPU regression ran 421 tests with 3 skipped and no failures. Task validation
reported 38 tasks, 14 requirements and 0 errors.

Local evidence is under `%LOCALAPPDATA%/TenderAI-c-regression80`.
`C-plus.json` SHA-256 is
`86ef3360774b44399b5d9d9f8b33bba6d052225e068bfe11c3cc71a07160a1e1`.
The questions manifest SHA-256 is
`2ccaf963ad6ab866acfb30f7ca1c97bc672854408f43db643f4c51cac4114847`.
The monitor and before/after hash files are stored alongside the output.
