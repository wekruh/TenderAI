# Reserved proposals: exploratory inference only

The frozen v4 proposal set contains 32 excerpts from five procedures.
All proposed targets remain pending human review and rights clearance.
The local exploratory run used V5 F, pinned Qwen2.5-3B NF4, seed 42,
greedy decoding, 160 identification tokens and 320 extraction tokens.
Only source text was passed to inference. The proposal fields were used
afterwards for a rough type comparison.

| Check | Result |
|---|---:|
| V5 outputs | 32/32 |
| Schema-valid outputs | 32/32 |
| Non-null expressions | 27/32 |
| Heuristic proposed-field to predicted-type agreement | 24/32 |

The last row uses a manually chosen mapping between different field
vocabularies. It is a diagnostic of category agreement and cannot establish
condition correctness. Proposed labels are incomplete and unreviewed, so
no full Exact Match, precision, recall or F1 is reported. For example,
two proposed financial-stability cases were classified as turnover, and
one similar-projects proposal was classified as staff language. These
disagreements require source review.

As a narrower diagnostic, seven manually selected single numeric thresholds
were compared on predicted type, field, operator and value. Five matched
all four components. This excludes multi-threshold cases and ambiguous
per-year versus average turnover cases. It ignores currency, scope,
periods and other qualifiers, and therefore does not establish complete
condition correctness. The selected indices and comparisons are recorded
in `score_numeric.py` and `numeric-subset.json` in the local run directory.

The initial V7-A load was stopped at 99.7% system RAM. A subsequent
lossless, tensor-verified 72-shard copy of the pinned base loaded safely.
The V7-A and frozen fallback runs completed on the same 32 excerpts.
The fallback switched zero cases and reproduced V5 exactly.

| Diagnostic | V5 | V7-A | Fallback |
|---|---:|---:|---:|
| Schema-valid | 32/32 | 32/32 | 32/32 |
| Heuristic type agreement | 24/32 | 23/32 | 24/32 |
| Single numeric threshold agreement | 5/7 | 6/7 | 5/7 |

The numeric subset requires type, field, operator and value to match.
These counts use the same heuristic mapping and manually selected subset
for each model. They do not establish a statistically meaningful difference.
The successful retry preserved the original source weights.

The frozen fallback requires numeric values in both outputs, a V5 value
absent from the source, and all V7 values present in the source. Of 32
cases, 12 lacked numeric values in one or both outputs, 19 had all V5
numeric values present, and one failed the V7 source-number check.
Each model returned a null expression in five cases. String-valued
conditions also do not supply numeric values to this rule. No case met
the switch condition.

The successful sharded V7 run sampled a peak of 65°C, 74.7% system RAM
and 3,800 MiB GPU memory. The original snapshot remained unchanged.

Raw outputs, the local diagnostic script, telemetry and the case-level
summary are in `%LOCALAPPDATA%/TenderAI-reserved-infer`. No training,
reference edits, human approvals or model promotion took place. This
exploratory inspection also exposes these excerpts to development and
should be recorded when planning a future independent final test.
