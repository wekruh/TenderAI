# V9 independent CPU contrast check

The staged prototype was frozen before access to the source-only fixture.
The input contains only IDs and text. Predictions were frozen before gold
was shared. No model, training or GPU was used.

## Isolation and evidence

The initial 16 cases comprised eight pairs covering operators, values, scope,
modality, exceptions, logic, missing context and conditions. A source-only
normalized exact-overlap check found one member matching the earlier 12-case
fixture. The whole pair was excluded before prediction inspection. The clean
set has 14 cases in seven pairs. It has zero normalized exact matches against
the checked repository fine-tuning files and the earlier fixture. This check
does not establish semantic or template independence.
The pinned multitask generator's V4 training source was also checked across
2,010 rows with zero normalized exact overlaps. Its generated tasks inherit
those source excerpts and do not constitute independent new examples.

| Artifact | SHA-256 |
|---|---|
| Staged module | `592c61a31404096a3ec22302e15279735da6ff145aaac18a9a140f81b3b44696` |
| Original inputs | `52a43a7665a24bd20a7a8261bf0e7274dfdd7ea2d7929ddeb807255ece1eb909` |
| Clean inputs | `8f64242893edd4a796125e07cafc723128bc74e8b7ac96b8f1c6fec93a4adfea` |
| Clean gold | `ade5fbdb4f18b37229a3c0b33a24b2b15ea2387e7a52a8fbf48086944bcecbec` |
| Frozen predictions | `78828823e54e8505eece8f234becafc230295e619b308db5241f51c1a9d6456e` |

Artifacts remain local under `%LOCALAPPDATA%/TenderAI-v9-contrasts` and
`%LOCALAPPDATA%/TenderAI-v9`. The original prediction file is retained.
The clean subset is joined by ID.

## Independent check

Three of 14 cases produced the exact supported V2 target. Eleven returned no
candidate, including one case whose gold status is unknown. Thus ten supported
cases were missed and one unknown case was left unanswered. One of seven pairs
had both supported targets correct. No-candidate output is not an explicit
unknown envelope. These are source-only synthetic results and cannot be
compared directly to the archived model-assisted development scores.

The historical V5/V7-A fallback was independently rerun on 22 development
cases. Core F1 was .7111 for V5 and .7273 for the fallback. Only ec_patch
switched. Fallback core precision was .6957 and recall .7619. The one-case
gain is exploratory.

## Checks

The full UTF-8 unit suite passed 370 tests with six skipped. Task validation
reported 38 tasks, 14 requirements and zero errors. The CPU run used one thread
and below-normal process priority. Defaults and training remain unchanged.
