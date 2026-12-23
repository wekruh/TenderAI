# Stage 17 — Offline CPU answer recovery

## Scope and design

Stage 17 compares typed field extraction, offline semantic intent routing, bounded scoped retrieval retry, and a gated hybrid. The incremental variant preserves the Stage 16 answer unless it is an explicit C+ insufficient-evidence abstention. It then attempts a typed retry. All answers remain unreviewed. No GPU inference, model download, training or application default changes were made.

The historical evaluation uses 100 Stage 15 questions. The runner exposes question and source metadata and scoped evidence to the predictor. Reference answers are loaded separately for scoring. Known document and procedure scope is supplied, so results do not measure open-corpus retrieval. Development used these questions repeatedly and cannot establish generalization.

## Initial development comparison

The original provisional Stage 15 rubric is used. F is full, P partial, W wrong and N unanswered, including correct abstentions.

| Arm | F | P | W | N |
| --- | ---: | ---: | ---: | ---: |
| Stage 16 | 69 | 4 | 3 | 24 |
| Rules | 32 | 1 | 0 | 67 |
| Semantic | 32 | 1 | 6 | 61 |
| Retry | 34 | 1 | 6 | 59 |
| Hybrid | 37 | 1 | 6 | 56 |

The initial semantic routing confused electronic permission with submission language and publication date with notice identifier. The location extractor also omitted a listed location. The hybrid inherited only three baseline answers in this comparison. Stage 16 answered one of ten negatives incorrectly. The initial Stage 17 arms abstained on all ten. The initial hybrid and retry losses motivated the answer-type guard and incremental design.

## Incremental development check

The guarded incremental replay used commits `2355faa` and `14c2711`. It preserved 96 baseline outputs and replaced four explicit abstentions with award decision dates. The dates were checked against the estimated award decision labels and references.

| Arm | F | P | W | N | Full with supported quote |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stage 16 | 69 | 4 | 3 | 24 | 56 |
| Incremental | 73 | 4 | 3 | 20 | 60 |

One inherited full answer has ambiguous quote support and is excluded from the supported count. The four recoveries were 015, 024, 042 and 051. The inherited incorrect answer to an unanswerable question remains. Inherited answers are unverified. The original rubric can credit relevant answers with substantial unrelated content. A stricter review would score some of those answers lower.

## Frozen fresh check

The earlier Stage 17 arms were evaluated on 24 frozen questions from three publicly sourced NI notices. The later incremental variant was not evaluated on this set. No further tuning or rescoring was performed on the fresh set.

| Arm | F | P | W | N |
| --- | ---: | ---: | ---: | ---: |
| Stage 16 | 10 | 0 | 0 | 14 |
| Rules | 9 | 0 | 0 | 15 |
| Semantic | 9 | 0 | 0 | 15 |
| Retry | 9 | 0 | 0 | 15 |
| Hybrid | 9 | 0 | 0 | 15 |

All six negatives were abstained on. Stage 16 answered ten of eighteen answerable questions, while each initial Stage 17 arm answered nine. Stage 16 missed the value and date paraphrases recovered by semantic routing. Semantic routing missed two contract date questions that Stage 16 answered. Several deadline, language and permission questions remained unanswered. The ten and nine full answers respectively had matching document, procedure and page references. This location check does not establish complete semantic support. Stage 16's procedure answer included adjacent headings and would be partial under the stricter rubric.

The sources were ingested from physical PDF pages with scoped KB retrieval of up to five passages. The prior 226 PDF hash screen and local identifier scan found no matches. Full historical procedure independence cannot be guaranteed. Questions and references were authored by the same researcher. All judgments are provisional and require independent human review. Three procedures and six negatives cannot establish general safety or performance.

## Reproduction

The initial comparison and fresh tables describe archived outputs from before the final guard. Replaying the current revision uses the updated guard and may differ. The incremental command reproduces the final development-only variant. Private Stage 15 inputs and frozen fresh PDFs are required. Use new output filenames outside the repository. The fresh runner requires NumPy for offline semantic routing and pypdf for ingestion.

```powershell
$b = "$env:LOCALAPPDATA\TenderAI-stage15\v2"
python scripts/stage17_replay.py --results "$b\combined.jsonl" --baseline "$b\stage14.jsonl" --prepared "$b\smoke\prepared.jsonl" "$b\prepared.jsonl" --output "$env:LOCALAPPDATA\stage17-dev-new.jsonl"
python scripts/stage17_replay.py --fresh "$env:LOCALAPPDATA\TenderAI-stage17-fresh" --output "$env:LOCALAPPDATA\stage17-fresh-new.jsonl"
python scripts/stage17_incremental.py --results "$b\combined.jsonl" --baseline "$b\stage14.jsonl" --prepared "$b\smoke\prepared.jsonl" "$b\prepared.jsonl" --output "$env:LOCALAPPDATA\stage17-incremental-new.jsonl"
python -m unittest discover -s tests -p "test_stage1[24567]*.py"
```

The targeted regression passed 66 tests, including 21 Stage 17 tests. The broad default-Python suite attempted 595 tests with nine import errors and 18 skips. Missing dependencies included Torch. The task validator reported 38 tasks, 14 requirements and zero errors. Private scoring scripts and results are under `%LOCALAPPDATA%/TenderAI-stage16-eval` and `%LOCALAPPDATA%/TenderAI-stage17-eval`. Manual audit decisions are recorded in the scoring scripts.

## Decision

Keep application defaults unchanged. The incremental result is a development-only gain. A new procedure-disjoint evaluation and independent human review are needed before deployment. Preserve citations, uncertainty and original review status.

