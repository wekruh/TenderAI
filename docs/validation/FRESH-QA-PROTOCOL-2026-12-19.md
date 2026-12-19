# Fresh question rehearsal

## Frozen inputs

Twenty English questions were selected from five indexed real procedures, four per procedure. The questions and reference answers are stored separately outside Git in the local `TenderAI-fresh-qa` directory.

| Artifact | SHA-256 |
| --- | --- |
| Questions | `be10e57c566c21b2ae00992fd5cab08f0dc897ed3860fe8ef6cb4d80a8a4a300` |
| Private references | `398022751f0256f64259dcecd39c9efd81ee962211ac6fbf6f437dfdb440e139` |

The freeze record was created at 2026-12-19 14:02 UTC before inference. Each cited physical PDF page was extracted directly and the source file hash matched the existing inventory. An independent agent checked source support and novelty against the earlier ten questions, the 30 evaluation cases and six focused probes. One question was reworded before freezing to remove an answer hint.

## Procedure

Verify the frozen question and reference hashes before grading. Give the inference process the questions and procedure scope only. Keep reference answers out of retrieval and generation. Grade the returned answer against the cited source page, recording complete, partial, wrong or abstained results. Preserve the frozen references after inference.

This is a selected rehearsal over previously indexed procedures. It does not establish performance on unseen procedures or constitute a human-approved evaluation dataset.
