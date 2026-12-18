# V2 source grounding experiment

The opt-in whole-candidate gate was evaluated on frozen V5 F outputs. It did not
improve extraction and should remain disabled. It abstains on any unverified
expression and is deliberately conservative. A lexical match alone cannot
establish semantic entailment, complete scope, or legal eligibility.

## Frozen comparison

The source text came from the same input messages used for the F runs. The
evaluator joined IDs and checked real document, procedure and page metadata.
The legacy score projection represents unknown expressions as null. This can
match a null reference even when the gate has only abstained. The V2 envelope
retains the unknown status. No F candidate was regenerated.

| Metric | Real F | Real gated | Synthetic F | Synthetic gated |
| --- | ---: | ---: | ---: | ---: |
| Exact | .3182 | .0455 | .8696 | .3696 |
| Core F1 | .7111 | .0000 | .9508 | .1972 |
| Atom F1 | .4444 | .0000 | .8525 | .1972 |

Real gate reasons were 7 unverified types, 10 unverified expressions and 5 null
candidates. Synthetic reasons were 23 unverified types, 6 unverified expressions,
10 null candidates and 7 supported candidates. The original numeric lexer also
missed sentence-final decimal numbers. Its frozen results remain unchanged.

## Additive diagnostics

The separate per-condition diagnostic preserves F outputs and reports literal
evidence without approving enclosing logic. It handles a sentence-final period
after a number while retaining the original quote. Real inputs had 17 non-null
candidates and 5 null candidates. Of 24 atoms, 9 fields lacked a supported
matcher and 15 had no unambiguous literal match. Synthetic inputs had 36 non-null
candidates and 10 null candidates. Of 58 atoms, 7 matched, 23 fields lacked a
matcher and 28 had no unambiguous literal match. All 16 real and 50 synthetic
identified spans were literal substrings of their source inputs.

Independent synthetic contrasts used reference candidates and swapped candidates
to test sensitivity without model generation. The whole gate abstained on all
12 own and 12 swapped candidates. The additive diagnostic matched 4 own atoms
and 2 swapped atoms. These results demonstrate limited coverage and possible
false matches. They do not establish extraction quality.

## Evidence and checks

Results are local under `%LOCALAPPDATA%/TenderAI-v2-grounding/`. The independent
fixture is pinned by SHA-256 in `scripts/audit_contrasts_v2.py`. The frozen gate
hash is `419f6af2a3ed4ba84a1865cb1a9c4d14a02f77e9e48f8c46bc47143444fee903`.
The UTF-8 regression ran 370 tests with 6 skipped and no failures. Task validation
reported 38 tasks, 14 requirements and zero errors. No GPU, training or downloads
were used. Source and model defaults remain unchanged.
