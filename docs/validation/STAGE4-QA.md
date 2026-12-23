# Stage 4 QA evaluation

## Scope

Experimental paths in `app/stage4_qa.py` leave application defaults unchanged. The same 30 previously examined English development questions and cached real retrieval hits were used. A is the recorded C+ baseline. B generates directly from retrieved context. C adds requested-field prompts and contextual ordering. D deterministically selects between A and C using citation and numeric checks. No reference answer or gold quote is passed to generation.

## Results

Run 2 is the final comparison. The first run used an underspecified output schema and many citations failed validation. Run 1 and CPU replay were diagnostic only. Run 2 used an explicit JSON schema. Scores below are provisional source/meaning judgments, with no human approval. F/P/W/N mean full, partial, wrong and abstained.

| Path | F | P | W | N |
|---|---:|---:|---:|---:|
| A | 16 | 2 | 4 | 8 |
| B | 8 | 2 | 1 | 19 |
| C | 9 | 2 | 4 | 15 |
| D | 13 | 2 | 5 | 10 |

The gate of at least 20 full, at most 3 wrong and 6 abstentions with no source regression was not met. D lost full answers 19, 24 and 30 relative to A and gained no full answers. D introduced wrong answers 19 and 24 and corrected no wrong baseline answers. D's conflicts on 07, 11 and 30 also suppress potentially correct answers. These are development results and cannot establish generalization.

## Failure analysis

C had nine citation-not-found rejections, four invalid structures, one invalid citation field and one unsupported number. For 09, 25 and 26 at least one quote was found in a different supplied page. For 01, 03, 10, 12, 17 and 20 at least one quote did not match the retrieved text exactly. For example 20 included an ellipsis and 01 altered punctuation or spacing. Nonmatching text may be a transcription, truncation or source-selection error, and does not establish fabrication. The literal quote check also cannot prove semantic support. C's 16 omitted differing page limits, 23 confused standard and normal changes, and 24 failed to define the metric. D can select such answers despite passing literal checks. Source/lot metadata is retained when available, but semantic scope and all requested conditions are not fully verified.

## Resources and reproducibility

The monitored run 2 used the existing local Qwen2.5-3B-Instruct model. Peak GPU temperature 69 C, RAM 58.9%, VRAM 3498 MiB, minimum free disk 99,768,991,744 bytes. No training, model download or default integration. Stage 4 runner requires monitored launch and offline model access. Private outputs and telemetry remain in the local application data directory, outside Git. Run with the local Stage 3 environment and sharded model using `scripts/stage4_run.py launch` with the work and base arguments. The runner uses cached retrieval and baseline, so runtime differences and intervention effects are not fully isolated.

## Decision

Keep C+ unchanged. The experiment did not demonstrate an improvement. Before further inference, investigate exact citation generation and the selector's acceptance of incomplete or incorrect claims. A future evaluation should preserve complete clause and scope evidence and use a new procedure-separated, human-reviewed test after development. No independent human review or final assignment validation was completed.

## Test evidence

python -m unittest discover -s tests -p 'test_stage4*.py' passed 11 tests. The equivalent Stage 2 and Stage 1 commands passed 7 and 5 tests. python scripts/validate_tasks.py reported 38 tasks, 14 requirements and zero errors. These checks do not establish semantic correctness.
