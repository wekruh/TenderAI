# Stage 9 structured table solver pilot

## Method

Extract PDF table rows with column headings and page provenance. The Python solver
selects a row and requested fields, retaining missing prices as unknown.
It abstains outside its supported question patterns or on ambiguity. No model
generation, GPU, training or downloads were used. Existing app defaults remain unchanged.

Replay the 23 Stage 8 questions and six additional questions fixed before the
solver run. The additional questions and references are stored separately outside
Git. This pilot reuses the same documents and is not an independent test.

## Provisional results

| Set | Python solver |
|---|---|
| Original 18 | 1 fully answered, 17 abstained |
| Stage 8 extra 5 | 2 fully answered, 3 abstained |
| Stage 9 extra 6 | 2 fully answered, 1 partial, 3 abstained |

The partial answer includes unrelated trailing text in a frequency field.
Two additional questions ask for blank prices or totals and were correctly
abstained on. One answerable additional question was missed. Abstentions in
the original set mostly reflect unsupported question types, not correct
unanswerability decisions. These are provisional manual assessments without
human approval.

Stage 8 had 5 fully correct in the original 18 and zero in the extra five.
Stage 7 had 7 fully correct in the original 18.
Those scores cover its full model pipeline; the Stage 8 price replay reports
12 accepted outputs across 23, which is not a fully correct count. The new
six have no Stage 8 paired generation. The solver is therefore not established
as an overall replacement or improvement.

## Paired examples

The solver answers S8-03 with quantity and frequency. Stage 8 omitted the
quantity and cited a different page. The solver answers S8-05 with monthly
frequency and the minimum interval; Stage 8 price replay rejected it.
S7-14 supplies frequency but omits the seven cuts in the reference, so full
credit is uncertain. S8-02 is the one blank-price question among the five
and abstention is appropriate. No net gain across all 23 is established.

## Limits and checks

Wrapped text and repeated headings may corrupt field boundaries. Scope is
limited to recognized table questions. Missing prices must never be interpreted
as zero. Source rows and page references should be checked before relying on
results. Additional independent procedures and human review remain necessary.

Run the CPU replay with `python scripts/stage9_replay.py --output <private-path>`.
Run `python -m unittest discover -s tests -p "test_stage9*.py"` and
`python -m unittest discover -s tests -p "test_stage8*.py"`.
The respective checks passed 10 and 11 tests. `python scripts/validate_tasks.py`
reported zero errors. Private PDFs, keys and outputs remain outside Git.
