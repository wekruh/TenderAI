# Optional null fallback replay

An experimental rule accepts a V7-A replacement for a null V5 expression only
when both outputs are valid, their type/scope/mandatory fields agree, and the
source is a single explicit English statement of a minimum number of similar
projects. It requires an exact numeric threshold and comparison match, with no
additional qualifiers. All other cases retain the existing numeric fallback or
V5. The narrow grammar intentionally abstains on paraphrases and other fields.
This is an optional offline experiment. The application default is unchanged.

| Replay | Cases | Existing numeric switches | New null switches |
|---|---:|---:|---:|
| Reserved proposals | 32 | 0 | 0 |
| Reviewed real development | 22 | 1 | 0 |

The reserved V7 proposal about submitting two references cannot establish a
count of similar projects from that wording. A separate V7 trade-register
condition was unsupported by the financial-statement-form excerpt. Neither
was accepted. Proposals remain unreviewed and rights uncleared.

On the repeatedly inspected 22-case development set, V5 and the optional rule
respectively scored 31.82% and 36.36% exact match, 71.11% and 72.73% core F1,
and 80.00% and 81.82% field F1. The existing numeric rule already produced
the entire difference. It switched `ec_patch`, removing an unsupported
availability condition and matching the reviewed scope. No new null switch was
observed, so there is no evidence of a benefit from the added rule. These
development results cannot establish independent generalization.

Replay uses `scripts/compare_v5_v7_null_fallback.py`. Pass `--help` for the
reserved `--sources` and reviewed `--development-data` modes. Outputs are new
JSON files with case decisions; development mode also reports recomputed
metrics after checking reference identity. The saved local outputs are
`%LOCALAPPDATA%/TenderAI-reserved-infer/null-fallback-reserved.json` and
`null-fallback-development.json` in the same directory. No model was loaded
or trained for this replay.
