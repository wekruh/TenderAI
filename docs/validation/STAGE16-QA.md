# Stage 16 — CPU field evidence evaluation

## Scope

The experiment replays the 100 frozen Stage 15 questions over cached evidence. It compares Stage 14, field selection, verification of Stage 14, and verification of selection. No model training, GPU inference, desktop interaction or application default changes were performed. The source records and answers remain unreviewed. Private inputs and outputs stay outside the repository.

## Method

The selector reads explicitly labelled fields within a single document, procedure, lot and version scope. It stops at adjacent headings and rejects conflicting scope. The verifier binds citations to scoped evidence and abstains when it cannot establish a supported answer. Exact source matching alone cannot prove that a claim answers the question. Estimated values must not satisfy requests for actual or final values.

Development used the Stage 15 questions and is therefore exploratory. Early extraction included adjacent headings and values. Commit `ce8a985` tightened field boundaries. Commit `9f89522` rejected estimated fields for actual-value questions and produced equivalent replay results on the development set. The cached KB scope audit found 456 matching C+ IDs in 99 KB rows. Scope conflicts and missing evidence remain reasons to abstain.

## Development results

The original Stage 15 provisional rubric is retained for comparison. F means full, P partial, W wrong and N unanswered. Correct abstentions are included in N. Counts are out of 100.

| Arm | F | P | W | N |
| --- | ---: | ---: | ---: | ---: |
| Stage 14 | 61 | 4 | 7 | 28 |
| Selection | 69 | 4 | 3 | 24 |
| Verification | 4 | 0 | 0 | 96 |
| Combined | 31 | 0 | 0 | 69 |

Selection gained eight full answers and lost none under the original rubric. It still answered one of ten unanswerable questions incorrectly. Combined abstained on all ten. The original rubric can credit answers containing unrelated material and does not establish citation support.

A separate stricter semantic pass treats substantive unrelated material as partial and checks the cited quote. Headings and relevant context are allowed. The same rule was applied to both baseline and candidates.

| Arm | F | P | W | N | Full with supported quote |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stage 14 | 57 | 8 | 7 | 28 | 40 |
| Selection | 67 | 6 | 3 | 24 | 56 |
| Verification | 4 | 0 | 0 | 96 | 4 |
| Combined | 31 | 0 | 0 | 69 | 31 |

One full answer in each baseline and selection has ambiguous quote support and is excluded from supported counts. Baseline 030, 045, 047 and 079 contain substantial unrelated content. The revised selector removes adjacent fields in 004, 014, 032, 050 and 059. In 023 both languages appear in the source, while the reference lists one. The reference and source wording in 075 warrant independent review. These are provisional judgments by an AI reviewer and are not human approval.

## Limitations and decision

The 100 questions cover ten documents, mostly short field questions, with only ten negatives. Documents and questions may share procedures, and historical uniqueness is not guaranteed. Development-set improvements are susceptible to tuning overfit. Citation location and lexical matching cannot establish semantic entailment or completeness. The verifier rejects many correct answers. None of the development arms meets the proposed full-answer and abstention targets. Keep defaults unchanged and obtain independent human review before considering deployment.

## Reproduction

Use the private Stage 15 cache with a new output path outside the repository. The first question is in the smoke prepared file.

```powershell
$b = "$env:LOCALAPPDATA\TenderAI-stage15\v2"
python scripts/stage16_replay.py --results "$b\combined.jsonl" --baseline "$b\stage14.jsonl" --prepared "$b\smoke\prepared.jsonl" "$b\prepared.jsonl" --output "$env:LOCALAPPDATA\TenderAI-stage16-eval\final-replay.jsonl"
python -m unittest discover -s tests -p "test_stage16*.py"
```

The CPU replay returned 100 records. Private scoring scripts and provisional results are stored under `%LOCALAPPDATA%/TenderAI-stage16-eval`. The scoring scripts retain the manual audit decisions and original and stricter rubric results. Replays require a fresh output filename because existing files are never overwritten.

## Fresh source check

A separate CPU check used 18 questions over three publicly sourced eTendersNI procedures. The researcher authored the questions and references, so this is an independent source check from the development set, without independent human adjudication. The KB was ingested from physical PDF pages and retrieved up to five passages within the supplied document and procedure scope. No dense retrieval or GPU was used. The selector followed by the verifier returned nine correct answers, six answerable abstentions and three unanswerable abstentions, with zero observed wrong answers. All nine citations matched the reference and normalized physical PDF text, page, document and procedure. Coverage was 9/18 and answerable recall was 9/15. No Stage 14 baseline was run on these questions.

The prior PDF hash screen covered 221 files and the local identifier scan found no matches. Complete historical procedure independence cannot be guaranteed. Three procedures and three negatives provide limited evidence of generalization or safety. Private artifacts and provenance are under `%LOCALAPPDATA%/TenderAI-stage16-fresh`.

The six answerable misses included three unsupported phrasings of estimated value or contract dates, two electronic tender permission questions and one request-to-participate deadline. No tuning was performed on this check.

The broader regression command below passed 45 tests. The Stage 16-only command passed 22 tests.

```powershell
python -m unittest discover -s tests -p "test_stage1[2456]*.py"
```
