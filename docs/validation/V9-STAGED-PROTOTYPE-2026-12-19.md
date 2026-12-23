# V9 staged extraction prototype

The CPU prototype detects exact source spans, records obligation and exception
cues, exposes proposed criteria and their logical paths, and composes a V2
proposal with a checked lossless V1 projection. It can independently parse a
small set of simple numeric requirements and correct or complete a single
candidate. It preserves complex candidate trees and qualifiers. The V2 proposal
is a schema representation, and its `supported` status does not establish
independent source verification. Stage annotations retain source cues for review.

The experiment uses archived F candidates and spans. No model was retrained or
run for fresh inference. The independent source-only test runs the narrow parser
without a model candidate. There were no GPU calls or downloads.

## Results

| Frozen input | Core F1 | Exact | Changed |
| --- | ---: | ---: | ---: |
| V5 real, 22 | .7111 | .3182 | 0 |
| V5 synthetic, 46 | .9508 | .8696 | 0 |
| V7-A real, 22 | .7143 | .3182 | 0 |
| V7-A synthetic, 46 | .9206 | .7609 | 0 |

These scores equal each corresponding archived F baseline. There were zero
exact gains or losses. The simple parser did not change any archived output.
The independent clean source-only set contained 14 cases. V2 exact was 3/14,
with 11 cases producing no candidate. V1-compatible exact was 3/12. The other
two cases could not be represented losslessly in V1. The initial 16-case
fixture was filtered before scoring because one pair overlapped an earlier
fixture. Predictions were frozen before gold release.

## Limitations

The parser handles a narrow grammar and rejects complex conditions. It records
exception cues and preserves existing logical structure, but it does not infer
new exception or conditional trees. Most per-criterion metadata comes from the
archived candidate. The parser can accept an archived span that omits a trailing
exception outside that span. Full-sentence context checks are required before
any production use. Source-only outputs and source cue matches remain proposals.
The small, inspected development sets cannot establish independent generalization.
Keep the production defaults unchanged.

## Evidence

Pipeline SHA-256 `592c61a31404096a3ec22302e15279735da6ff145aaac18a9a140f81b3b44696`.
Local predictions, paired scores and regression logs are in
`%LOCALAPPDATA%/TenderAI-v9/`. Independent source and gold hashes are recorded in
the local `TenderAI-v9-contrasts` evidence. No source texts or model weights
are included in this report.

`PYTHONUTF8=1 python -m unittest discover -s tests -v` ran 379 tests with 6
skipped and no failures. `python scripts/validate_tasks.py` reported 38 tasks,
14 requirements and zero errors. CPU evaluation used one thread.
