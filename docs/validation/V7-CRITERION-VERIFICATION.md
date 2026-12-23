# Criterion decomposition and source checks

The experiment checks saved V5 F proposals against the original excerpt without
using references to make decisions. The expression is traversed as a tree with
stable paths. AND, OR and NOT are preserved. A missing literal value or explicit
numeric exact-bound conflict makes the whole expression unresolved. Qualifier
warnings remain advisory. The method cannot verify scope, semantic equivalence,
all operators or exceptions. Every result requires review.

## V5 F exact-match error review

The 15 mismatches among 22 inspected development excerpts fall into the following
primary groups. Categories overlap and reflect the archived reference comparison.
Source interpretation may require further review.

| Examples | Main discrepancy |
|---|---|
| euspa_t5 | Equivalent and compliance alternatives represented differently |
| euspa_t6 | Source specifies an exact count while the reference uses a lower bound |
| hpc_p1 | Additional geographic/domain qualifier |
| hpc_p2 | Missing experience condition |
| hpc_p3 | Missing staff count and role linkage, differing type |
| hpc_eu_team | Location inferred as data location, reference expression is null |
| hpc_sv1 | Additional availability, response and accessibility conditions |
| eacea_senior | Role qualifier representation differs |
| eacea_training | Optional recommendation classified as mandatory, scope differs |
| ec_parf | Submission count not extracted, type and scope differ |
| ec_patch | Additional availability condition and differing scope |
| ec_lang_b2, ec_lang_c1 | Extra role qualifier |
| budg_ai | Mandatory status differs |
| hpc_min_req | Scope and mandatory status differ |

Source/reference discrepancies need independent adjudication. No reference was
changed. The checked excerpts have already informed development decisions.

## Results

| Real development metric | F | Guarded |
|---|---:|---:|
| Core F1 | 71.11% | 68.42% |
| Precision | 66.67% | 76.47% |
| Recall | 76.19% | 61.90% |
| Exact match | 31.82% | 27.27% |
| Schema validity | 100% | 100% |
| Field F1 | 80% | 78.95% |

Three expressions became unresolved and one exact match was lost. On the
46 synthetic examples Core F1 remained 95.08% and exact match 86.96%.
The guard is useful as a review warning candidate. Its recall loss argues
against enabling automatic rejection as the default.

Run `python scripts/evaluate_criterion_verification.py --predictions <F-predictions> --data <source-jsonl> --out <new-local-report>`.
Use `--synthetic` for the V4 synthetic test split. Reports contain per-case
diagnostics and must be retained locally when derived from private material.
