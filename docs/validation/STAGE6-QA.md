# Stage 6 — Cached evidence binding

The 30 previously inspected development questions were replayed for each Stage 5 format. No model inference or GPU was used. The source binder returns original text and metadata after lexical, numeric, unit and scope checks. Acceptance requires semantic review. It does not establish entailment or completeness.

## Provisional results

Using Stage 5's unreviewed content grades, rejected answers count as abstentions. Order is full / partial / wrong / abstained.

| Format | Raw | After lexical binding |
|---|---|---|
| A | 17/6/7/0 | 15/4/6/5 |
| B | 20/4/5/1 | 20/1/3/6 |
| C | 20/3/6/1 | 15/1/5/9 |

The corrected replay preserves the requested source when it passes lexical checks. B accepted 25 outputs, including 3 wrong and one non-answer. It rejected 3 partial and 2 wrong answers. A non-answer accepted by the lexical check is counted as abstention in the table. All accepted rows still require source review. These counts cannot establish source-supported accuracy.

## Source review

The original B IDs were missing or invalid for 08 and 20. Reviewing the full original cited blocks found approximately 16 of the 20 raw full answers with clear support, subject to context and rubric review. The original 01 block did not include the near-site limit and 18 reversed precedence. The original 04 and 09 blocks contained the relevant rules. Full blocks can include the supporting rule even when a selected short span omits it. A block-level judgment does not validate the emitted span.

The corrected replay recovered 08 and 20 lexically. Source binding can still select misleading spans. Examples include 09 (currency quotation does not establish exchange risk), 18 (precedence reversed), 21 (account use rather than cloud permission) and 25 (review activities rather than early life support). About 12 of 20 selected spans appeared clearly relevant in a conservative review. This estimate depends on context and is not independent human validation. The gains and losses are not a demonstrated improvement in supported answers.

The target of 20 supported full answers, at most 3 wrong, at most 6 abstentions and zero unsupported acceptances was not met. No default integration is justified. Preserve the current baseline. Further evaluation should verify the selected span's scope and meaning before accepting it, and use new procedure-separated documents.

## Reproduction

Private inputs and replay outputs remain outside the repository in the local Stage 5 directory. The replay command is `python scripts/stage6_replay.py --input "$env:LOCALAPPDATA/TenderAI-stage5/audit-input.json" --output "$env:LOCALAPPDATA/TenderAI-stage5/stage6-replay.json"`.

`python -m unittest discover -s tests -p "test_stage6*.py"` passed 9 tests. `python scripts/validate_tasks.py` reported 0 errors. No human review or final validation is claimed.
