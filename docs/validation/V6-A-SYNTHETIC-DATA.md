# V6-A synthetic data release

## Release

The local corpus is `%LOCALAPPDATA%/TenderAI-v6-synthetic`. It contains
2,500 training rows and 100 synthetic validation rows. Training combines
1,250 stratified rows from the V4 training split with 1,250 newly authored
synthetic rows. Validation contains only 100 new synthetic rows. No real
documents, review drafts or real development labels were used to generate
training examples.

| File | SHA-256 |
|---|---|
| manifest.json | 14cf688b71d399c0e881ea1b785767a95e6f5885f4cdb5e2b744bede8c7dd11d |
| train.jsonl | 0b85f5c2028889bdde0c30b30f98b2ebb56e82b71be36ae36ad8c328e72f667b |
| valid.jsonl | 44572b55318d6c654ce2f4d01ddaa70fe2aa25f6c9e1af8e14a54c838dba80e7 |

The generator constructs target expressions from the same sampled values
used to render the prose. It includes alternatives, combined staff
conditions, qualifications, financial thresholds, qualifiers and optional
nonrequirements. The authored grammar uses a limited set of styles and
does not reproduce the full complexity of real tender documents. Generated
family counts are uneven because fixed clauses are deduplicated.

## Separation and verification

New validation families are project_value, experience, delivery and
response. They are absent from the new training families and templates.
Synthetic procedure IDs have distinct split prefixes. Historical V4
training rows retain their original metadata. Some lack procedure IDs,
and historical semantic concepts overlap the new validation families.
Complete procedure independence cannot be proven for the historical rows.

Normalized text uniqueness was 2,500/2,500 and 100/100, with zero
cross-split overlap. Exact normalized overlap with the old V4 validation,
synthetic test and real development excerpts was zero. These checks
do not detect all paraphrases or establish real-world generalization.
Schema validation found zero errors. Maximum user message lengths were
294 and 130 characters respectively. Token limits must also be checked
with the training tokenizer.

```powershell
python -m finetune.synthetic_v6 --old data/finetune/v4 --out NEW_LOCAL_DIRECTORY
python scripts/audit_synthetic_v6.py --corpus NEW_LOCAL_DIRECTORY
python -m unittest discover -s tests -p test_synthetic_v6.py -v
```

The audit passed and two generator tests passed. Output directories must
be new. The manifest records the input and generator hashes. Keep the
released corpus local and preserve its pinned hashes for training.
