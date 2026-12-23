# TenderAI V5 presentation notes

## What we tried

TenderAI extracts structured tender requirements with source provenance and
supports grounded document search. The V5 experiment tested whether moving
from Qwen2.5-1.5B to Qwen2.5-3B improves extraction using the same synthetic
training corpus. We trained a new QLoRA adapter on the pinned 3B revision.
The 22 real examples were already used for development and cannot serve as
an independent final test.

## Engineering problems and responses

| Symptom | Response and outcome |
|---|---|
| The Colab profile required 10 GiB, while the RTX 4060 had 8188 MiB. | Added a separate low-VRAM profile with NF4, gradient checkpointing, batch size 1 and accumulation 8. The original guard remains. Smoke and 64-example pilot passed. |
| The first Windows full run exited with native access violation 0xC0000005 while loading shards. | Retried in a fresh output directory. The retry completed 502 optimizer steps over two epochs. The native crash cause remains unproven. |
| Windows Git checkout converted LF to CRLF and exact-byte corpus hashes failed. | Verified normalized line endings without changing examples. A separate source copy and LF data preserve compatibility with the completed run's source hashes for resume. Checkpoint validation passed; no further training was performed. |
| Public source PDFs were absent after the clone. | Recovered nine public files using the pinned manifest hashes. Strict excerpt matching found 19/22, with three previously documented formatting mismatches. No labels were changed. |
| Windows tests exposed temporary SQLite cleanup and symlink permission problems. | Closed SQLite connections before cleanup. Regression completed with 260 passed and 6 skipped out of 266. Two skips concern symlink permissions. |

Training took 4554.7 seconds. Best validation loss was 0.00132349 at step
400 and training loss was 0.0199831. Peak PyTorch allocation was 5.07 GB.
Sampled total GPU use reached 7867 MiB and system RAM use 13.79 GB.
All 504 exported adapter tensors matched the selected checkpoint.
See [training evidence](validation/V5-WINDOWS-TRAINING-2026-12-17.md).

## What the results mean

| Real development metric | V3 | V4 | V5 | Initial target |
|---|---:|---:|---:|---:|
| Core F1 | 59.09% | 57.78% | 59.09% | 70% |
| Exact match | 18.18% | 22.73% | 27.27% | 35% |
| Schema validity | 86.36% | 81.82% | 77.27% | 95% |
| Field F1 | 72.73% | 66.67% | 72.73% | 80% |

V5 achieved 100% synthetic Core F1 and exact match on 46 examples.
Real precision was 56.52% and recall 61.90%. V5 tied V3 on real Core F1,
improved exact match and reduced schema validity. Device, precision and base
size differ across versions, limiting causal comparisons. Synthetic template
IDs are disjoint, but missing procedure IDs prevent full independence checks.
The original JSON parser can accept trailing text. A valid score alone does
not guarantee a single clean JSON response.

Examples include a missing ISO alternative, changed staff counts, invented
qualifiers and a missed patch deadline. Some references are also ambiguous
or incomplete. The source explicitly says exactly two projects in one case
where the reference uses a minimum. See the [case review](validation/V5-ERROR-ANALYSIS.md)
and [data audit](validation/V5-DATA-AUDIT-2026-12-17.md).

## Demonstration and limitations

The English PDF diagnostic used the base model and page BM25 within known
documents. One case missed its gold page and abstained, while two returned
cited passages. This does not establish full hybrid retrieval or V5 QA
accuracy. The application default remains unchanged because the real
extraction targets were missed.
See [evaluation evidence](validation/V5-WINDOWS-EVALUATION-2026-12-17.md)
and [inference experiments](validation/V5-INFERENCE-EXPERIMENTS.md).

For the live demonstration, show a source page, the extracted structure,
an abstention and the training/evaluation evidence. Explain that the
22 examples are development data. Next, collect independently reviewed
procedures, separate them before training and evaluate source-grounded
conditions and qualifiers on the held-out set.

## Exploratory inference experiments

All five methods used the frozen V5 adapter and the same 22 development
examples. These results are exploratory and do not establish performance on
unseen procedures.

| Method | Core F1 | Schema valid | Exact | Field F1 |
|---|---:|---:|---:|---:|
| A Original | 59.09% | 77.27% | 27.27% | 72.73% |
| B Grounding instruction | 59.09% | 77.27% | 36.36% | 77.27% |
| C Schema-constrained | 59.09% | 100% | 27.27% | 77.27% |
| D Two demonstrations | 63.64% | 50% | 22.73% | 72.73% |
| E Evidence then extraction | 69.77% | 81.82% | 31.82% | 79.07% |

C fixed schema validity without improving core F1. D lost six previously
schema-valid cases. E improved condition agreement but lost schema validity
on ec_patch and exact agreement on budg_ai. Mean latency rose from 3.40 s
for A to 4.56 s for E. Whole-response JSON validity was 21/22 for A and D,
and 22/22 for C and E. The legacy parser can accept trailing content.
See the [experiment report](validation/V5-INFERENCE-EXPERIMENTS.md).

The final Windows regression ran 273 tests in 10.926 seconds. 267 passed and
6 were skipped. The earlier 266-test run preceded the inference experiments.
The final log is stored locally under
`%LOCALAPPDATA%/TenderAI-v5/final-regression.log`.

We have not started V6. First adjudicate disputed source interpretations,
then test evidence extraction combined with constrained decoding under a
controlled protocol. Obtain new human-reviewed real examples separated by
procedure before making a new training or deployment decision.

## Phase 3 and 4 results

F combined evidence identification with schema-constrained extraction.
It reached 71.11% Core F1, 66.67% precision, 76.19% recall, 100% schema
validity, 31.82% exact match and 80% Field F1. Its improvement over E
came from one case, hpc_sv1, which still contained extra conditions.
Mean latency rose from 4.56 s for E to 4.64 s for F.
G added a grounding instruction and reached 53.33% Core F1. H combined
that instruction with constraints and reached 59.09%. These results
come from the same 22 inspected excerpts. F is a candidate for independent
evaluation only. The application default remains unchanged.

The source collection added 31 candidate PDFs. Together with nine legacy
records, the audit checked 40 distinct PDF hashes and found 132 near-duplicate
page pairs. Fifteen groups received tentative planning partitions, with
11 train, two validation and two test groups. All nine legacy PDFs were
excluded from planning. All 40 records remain
quarantined because reuse rights are unconfirmed. No V6 training or
independent evaluation was performed. Human review of rights, provenance,
versions and labels remains necessary.

The F–H regression ran 277 tests, with 271 passed and six skipped.
The first summary attempt failed on a Python import path and was corrected
without repeating GPU runs. The data preparation tests passed 3/3.
See [F–H experiments](validation/V5-FGH-EXPERIMENTS.md),
[source collection](validation/V6-SOURCE-COLLECTION.md) and
[data preparation](validation/V6-DATA-PREPARATION.md).
