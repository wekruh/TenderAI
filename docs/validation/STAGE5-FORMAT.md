# Stage 5 — Output format comparison

## Design

Thirty previously examined development questions, the same retrieved contextual
blocks and question fields, local Qwen2.5-3B-Instruct, identical decoding budget
(420 new tokens). Only the system format instruction varies. A requests a
short answer, B adds an evidence ID, C requests JSON with document, page and
verbatim quote. Input payload hashes and raw outputs are retained locally under
the Stage 5 output directory. No reference answers are supplied. These are
provisional development scores, not a blind evaluation or human approval.

## Results

| Format | Full | Partial | Wrong | Abstained | Generation seconds |
|---|---:|---:|---:|---:|---:|
| A short | 17 | 6 | 7 | 0 | 45.77 |
| B evidence ID | 21 | 3 | 5 | 1 | 43.16 |
| C JSON | 20 | 3 | 6 | 1 | 146.28 |

Scores describe raw answer meaning before validation. B has a syntactically
valid in-range evidence ID for 25/30 responses. Of the five rejected for ID
format, two were full, two partial and one wrong. The 25 accepted comprise
18 full, two partial, four wrong and one abstention. An in-range ID alone
does not establish support. For example, 01 cites a block without the
distance limit and 25 cites a block with the support heading but no explicit
purpose. The 18 is therefore an upper bound for supported full answers.

C validator accepted 15/30, including 11 full, one partial, two wrong and
one abstention. It rejected nine full, two partial and four wrong raw answers.
The rejected full answers are not automatically safe to release. Examples of
accepted errors include confusing standard and normal changes. Validation
checks literal citation membership and numbers, not semantic entailment.

## Safety and limitations

The 30 questions were previously examined. Manual grades are provisional.
A and B do not use the C validator, so raw accuracy and end-to-end grounded
accuracy must be distinguished. The format instructions also change output
requirements and generation length. A single run is not a statistical
estimate of reproducibility. No new model or training was used.

The monitored run retained telemetry in the local Stage 5 directory.
Resource thresholds were enforced by the Stage 1 monitor. No default
application behavior was changed.

## Checks

Run `python -m unittest discover -s tests -p test_stage5_run.py` and
`python -m unittest discover -s tests -p test_stage4_qa.py`.
Both passed, 2 and 9 tests respectively.
`python scripts/validate_tasks.py` reported 0 errors.

## Interpretation

The evidence ID format is promising for reducing formatting burden.
Source IDs need semantic support checks and scope verification before
integration. Evaluate on new procedures after development. Human review
remains pending.
