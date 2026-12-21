# Stage 19 — Scoped PDF index and MiniLM routing

## Scope and method

The CPU index preserves physical pages and source scope. Deterministic field routing and a locally cached MiniLM intent router were compared using the same indexed documents. The historical set contains 100 questions and the reused Stage 17 set contains 24 questions. Known document and procedure scope is supplied. Neither set is a new independent holdout. No model training or application default changes were made.

The monitored model pass used the local model offline. Replay consumes saved intents and does not need another model pass. The optional geometry sidecar from `37c3cd6` was exploratory and was not used in scoring. On the two table examples, word positions were distinct, but text-based table detection split or merged words and rows. The line-based strategy found no tables. These observations do not establish reliable table extraction.

## Historical results

F means full, P partial, W wrong and N unanswered. Correct abstentions are included in N. Scores use the original provisional rubric and have no independent human approval.

| Arm | F | P | W | N | Full with document, reference page and PDF span match |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stage 17 incremental | 73 | 4 | 3 | 20 | 65 |
| Index rules | 34 | 1 | 0 | 65 | 34 |
| MiniLM | 58 | 1 | 0 | 41 | 58 |
| Index fallback | 50 | 5 | 1 | 44 | 50 |
| MiniLM fallback | 59 | 1 | 0 | 40 | 59 |
| Stage 19 incremental | 77 | 4 | 3 | 16 | 69 |

The span audit checks document identity, reference physical page and whitespace-normalized quote against PDF text. It does not establish entailment. Eight Stage 17 full answers fail this check. Three cite page 1 instead of the reference page and five have no structured sources. The new typed citations matched the physical PDF spans. An earlier inherited support flag of 36 for MiniLM was stale and is not used here.

MiniLM recovered four Stage 17 non-full answers and lost 19 full answers when used as a replacement. The incremental arm preserves 96 outputs and replaces only four explicit abstentions, 007, 034, 052 and 058. The latter three are deadline questions and the first is electronic permission. The original wrong bank-account answer 091 remains inherited and unverified. All ten unanswerable questions were answered incorrectly once by Stage 17 and the incremental arm. Standalone new arms abstained on all ten. The London location answer 054 is partial because it omits a listed location. Yes/no answers are assessed against permission labels, including negative values. Estimated fields retain their source qualifiers.

The incremental guard requires an explicit abstention, a typed candidate, matching document, procedure, lot and version, and a quote in the indexed page. It preserves existing answers without verifying them. The fallback arms in the table are separate experiments and can lose previously correct answers. Incremental gains were checked on saved predictions without a second model pass.

## Reused 24-question check

| Arm | F | P | W | N | Full with document, reference page and PDF span match |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stage 17 | 9 | 0 | 0 | 15 | 9 |
| Index rules | 11 | 0 | 0 | 13 | 11 |
| MiniLM | 16 | 0 | 0 | 8 | 16 |
| Index fallback | 11 | 0 | 0 | 13 | 11 |
| MiniLM fallback | 16 | 0 | 0 | 8 | 16 |

All six negatives were abstained on. MiniLM gained seven full answers and lost none relative to Stage 17. Index rules gained four and lost two. A retrospective supplement of Stage 17 abstentions with MiniLM implies 16/0/0/8, but the Stage 19 incremental runner was not run on this set. This is a diagnostic, not a measured incremental result.

## Limitations

The historical set informed development, and the reused set was already examined in Stage 17. Source scope is supplied. The original rubric may credit incomplete or extraneous material. Span matches do not establish field role, hierarchy, completeness or correct interpretation. Table weights, multiline labels, dates across sections and list completeness require independent review. Ten and six negatives provide weak evidence about false-answer rates. Keep defaults unchanged and evaluate on new procedure-disjoint data with human review.

## Reproduction

Private inputs, the index and the saved model intents are required. Build and model modes are available in `scripts/stage19_replay.py`. Use new output filenames outside the repository. The model mode requires a verified local model and invokes resource monitoring. Historical replay and the incremental comparison use saved outputs.

```powershell
python scripts/stage19_replay.py replay --index-dir <index-dir> --questions <questions.json> --baseline <stage17-baseline.jsonl> --intents <saved-intents.jsonl> --output <new-private-predictions.jsonl>
python scripts/stage19_incremental.py --predictions <new-private-predictions.jsonl> --questions <questions.json> --index-dir <index-dir> --output <new-private-incremental.jsonl>
```

The initial comparison used `eeffa11` and `7fb7748` with the replay runner in `baf0905`. The incremental guard is in `82204fa`. Private scoring scripts and results are under `%LOCALAPPDATA%/TenderAI-stage16-eval` and `%LOCALAPPDATA%/TenderAI-stage19-eval`. The private prediction cache is under `%LOCALAPPDATA%/TenderAI-stage19`. Source and answer data remain outside the repository.
