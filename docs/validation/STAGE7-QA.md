# Stage 7 fresh-procedure context comparison

## Scope

The frozen set contains 18 questions across three UK council procedures, six
per procedure. Fifteen were considered answerable and three unanswerable.
The source list and local SHA-256 hashes were checked against the downloaded
PDFs. The novelty screen searched available project records for council names.
Complete historical hash coverage was unavailable, so novelty is provisional.
The PDFs, question keys, raw outputs and manual grades remain outside Git.
No human review or permission for redistribution is implied.

Sources

- [Coxhoe invitation to tender](https://coxhoeparishcouncil.gov.uk/wp-content/uploads/2026/01/1.-Coxhoe-Parish-Council-Grounds-Maintenance-Tender-2026-Part-1-Invitation-to-Tender.pdf)
- [Vigo invitation to tender](https://www.vigo-pc.gov.uk/_UserFiles/Files/VPC%202027%20-%202031%20-%2001%20-%20Invitation%20to%20Tender.pdf)
- [Telscombe tender](https://www.telscombetowncouncil.gov.uk/wp-content/uploads/2026/08/Contract-3-tender-PDF-4.8.26.pdf)

## Method

An isolated index was built from the three PDFs. One local Qwen2.5-3B
generation per question used actual retrieved evidence. Stage 6 and Stage 7
were applied to the same generated answer and evidence. Stage 7 keeps the
requested evidence ID and its original retrieved text and metadata. Lexical
screening is not proof of entailment. The retrieved context can be truncated
and may omit linked clauses or scope metadata. The experiment does not
change application defaults.

## Provisional results

| Outcome | Stage 6 | Stage 7 |
|---|---:|---:|
| Fully correct and supported | 8 | 7 |
| Partial | 2 | 1 |
| Wrong | 2 | 1 |
| Abstained | 6 | 9 |
| Correct abstentions on unanswerable questions | 2/3 | 2/3 |

Grades are provisional, without human review. Stage 7 lost two fully correct
answers and one partial answer. The lower wrong count comes with more
abstentions. This small sample cannot establish general improvement.
One unanswerable question was incorrectly answered by both methods.

## Reproduction and safety

The runner requires local model and retrieval assets and a monitored launch.
Use a fresh work directory containing the frozen questions and source PDFs.
The command form is

`python scripts/stage7_run.py launch --work <work-directory> --base <local-sharded-model>`

Run the lightweight checks with

`python -m unittest discover -s tests -p test_stage7_context.py`

`python -m unittest discover -s tests -p test_stage7_run.py`

The recorded monitor sampled 53°C maximum GPU temperature, 3,494 MiB
maximum VRAM and 59.8% maximum RAM, with about 99.24 GB minimum free disk.
The monitor has sampling gaps and cannot rule out unobserved peaks.
PyTorch emitted an SDPA warning. It does not establish a correctness failure.
No training or application integration was performed.
