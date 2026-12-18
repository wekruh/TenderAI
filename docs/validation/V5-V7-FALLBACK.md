# V5/V7-A source-only fallback study

Freeze this rule before scoring. Use V5 F unless both outputs have valid
schemas, V5 contains at least one numeric condition value absent as a
numeric token from the source excerpt, and V7-A contains at least one
numeric condition value with all such values present in the excerpt.
The rule never reads reference labels for routing. Numeric tokens ignore
thousands separators. Written numbers, units and semantic associations
are not verified. A matching number may describe an unrelated condition.

Evaluate the frozen rule on the reused 22 development cases. Report
paired exact and core outcomes and aggregate precision and recall.
This is exploratory and does not authorize deployment or training.

## Observed result

The frozen rule switched only ec_patch on the 22 development cases.
Core F1 rose from 71.11% to 72.73%, precision from 66.67% to 69.57%,
and recall remained 76.19%. Exact match rose from 31.82% to 36.36%
with one gain and no losses. Both models matched exactly on four cases,
V5 alone on three, V7 alone on three, and neither on twelve.
The switch is one case and requires independent validation.
The initial invocation used an incorrect V7 directory and failed before
scoring. The corrected invocation used eval-real/predictions.jsonl.
Evidence is local in %LOCALAPPDATA%/TenderAI-v7-data/fallback-study.json.
