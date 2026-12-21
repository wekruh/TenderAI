# Stage 22 — Scoped evidence and verification

## Method

CPU-only paired replay compares the cached Stage 19 incremental answers with
same-page scoped candidates, cross-page candidates, strict verification and a
targeted fallback. All arms receive the same question, known document/procedure
scope, index and cached answer. The targeted arm is a later intervention and
is enabled explicitly. No model inference or training is performed.

The historical set has 100 questions over ten documents. The reused primary
set has 40 questions over five UK4 notices and the supplemental set has 16
questions over two ITTs. Answerable/absent counts are 90/10, 35/5 and 14/2.
These sets informed development or were previously examined. They cannot
establish unseen-document performance. The index and answers are unreviewed.
Stage 20 documents and source rights are described in [Stage 20](STAGE20-QA.md).

## Final frozen results

F means full, P partial, W wrong or unsupported, and N unanswered. N includes
correct abstentions. Scores are provisional semantic judgments using the
earlier frozen references, with manual inspection of changed outputs. They are
not human-approved. Unsupported new strings are never automatically full.

| Set and arm | F | P | W | N | Wrong on absent |
| --- | ---: | ---: | ---: | ---: | ---: |
| Historical Stage 19 | 77 | 4 | 3 | 16 | 1/10 |
| Historical scope / cross | 75 | 5 | 4 | 16 | 1/10 |
| Historical strict | 37 | 1 | 1 | 61 | 0/10 |
| Historical targeted | 76 | 5 | 3 | 16 | 1/10 |
| Primary Stage 19 | 26 | 0 | 6 | 8 | 1/5 |
| Primary scope | 29 | 0 | 4 | 7 | 1/5 |
| Primary cross | 30 | 0 | 4 | 6 | 1/5 |
| Primary strict | 12 | 0 | 0 | 28 | 0/5 |
| Primary targeted | 30 | 0 | 4 | 6 | 1/5 |
| Supplemental Stage 19 | 9 | 1 | 4 | 2 | 0/2 |
| Supplemental scope / cross | 8 | 0 | 6 | 2 | 0/2 |
| Supplemental strict | 0 | 0 | 1 | 15 | 0/2 |
| Supplemental targeted | 9 | 1 | 3 | 3 | 0/2 |

Scope and cross produce identical grades except for primary 017. The
cross-page arm joins the amount excluding VAT on page 1 to the amount
including VAT on page 2 after a numbered page heading. Both spans are
required. Scope alone abstains.

Targeted full-answer gains/losses against Stage 19 are historical +009 and
−054/069, primary +006/017/025/038 with no losses, and no supplemental
change. Historical 054 drops the more specific location and 069 selects an
unrelated TUPE pricing clause. Primary 026 still inherits an incorrect
framework-wide value for a specific lot. Supplemental 006 changes from wrong
to unanswered. Scope alone loses supplemental 014 and changes 015 from
partial to wrong. Targeted preserves both cached answers.

For the 56 Stage 20 questions, the complete grade changes relative to Stage 19
are listed below. Unlisted grades are unchanged.

| Arm | Primary changes | Supplemental changes |
| --- | --- | --- |
| Scope | 006 N→F, 025/038 W→F | 014 F→W, 015 P→W |
| Cross | Scope changes plus 017 N→F | Same as scope |
| Strict | 006/017 N→F, 025/038 W→F, 013/024/026/031 W→N, 001/002/003/007/010/012/014/019/021/027/028/029/030/034/035/036/037/039 F→N | 001/003/004/005/007/009/012/013/014 F→N, 006/010/011 W→N, 015 P→N |
| Targeted | 006/017 N→F, 025/038 W→F | 006 W→N |

## Evidence and limitations

Each new extraction was checked against indexed document, procedure, lot,
version, SHA-256, page and exact character offsets. Targeted has 39, 12 and
1 new extractions respectively, all exact indexed spans, plus 61, 28 and
14 inherited unverified results including inherited abstentions. The remaining
0, 0 and 1 results are abstentions.
An exact span does not prove that it answers the question. Examples include
framework-wide values used for a lot, incomplete enterprise lists, and unrelated
clauses. In historical 009 the flattened source row contains Cost at 18%,
Quality at 82%, and a separate Type Quality / Weighting 100% column. Its
hierarchy warrants human inspection.

Strict verification removes many previously full answers, including answers
outside the typed fields. Targeted retains some cached answers without
verification and therefore retains their risks. Historical and primary each
still answer one absent question incorrectly. The small, clustered samples and
known scope limit generalization. No deployment or default changes were made.

An earlier working-tree replay produced different results before the final
scope and verifier changes. Its historical scope/strict F counts were 74/39,
primary 27/21 and supplemental 8/4. These preliminary results used an
unfrozen working tree and are retained privately for audit. The table above
is the final frozen comparison. The subsequent numbered-page-heading and
punctuated lot-title corrections were evaluated on these same development
sets. They are not independent validation.

## Reproduction

The runner uses saved private questions, cached predictions and scoped index
manifests. Use new output filenames outside the repository. The baseline key
is `output` for historical incremental data and `stage19` for Stage 20.

```powershell
python scripts/stage22_replay.py --targeted --questions <questions.json> --baseline <baseline.jsonl> --baseline-key <output-or-stage19> --index-dir <index-dir> --output <new-private-output.jsonl>
python -m unittest discover -s tests -p "test_stage22*.py"
```

For primary and supplemental, pass both smoke and batch baseline files after
`--baseline`. The final run passed 26 Stage 22 tests. The harness is
`ea21d07`, scope index `89410a3`, verification `e48867a`, targeted policy
`7fdbd0a`, final verification `6d0fc71` and final scope corrections
`b0f06db` and `f622e14`. The final run passed 31 Stage 22 tests.
Private replay, scoring and span audits are under
`%LOCALAPPDATA%/TenderAI-stage22-release`.
