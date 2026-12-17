# V4 real extraction readiness

## Evidence and interpretation

The archived V3 run in `outputs/v3-real-eval-a66b56aa4b/` evaluated
22 human-verified excerpts from six procedures. The files are local outputs
and may be absent in a fresh checkout. The saved settings record MPS,
float16, greedy decoding and 320 new tokens. Re-scoring the raw outputs
with the current scoring code gives

| Metric | V3 |
|---|---:|
| JSON validity | 1.0000 |
| Schema validity | 0.8636 |
| Exact match | 0.1818 |
| Core condition F1 | 0.5909 |
| Full atom F1 | 0.2273 |
| Scope accuracy | 0.6818 |

The comparison is a development result. All 22 outputs have been inspected.
No independent, newly approved real test set is established. Human review
metadata is retained as recorded and has not been authenticated by this audit.

The automated error tags overlap. Six examples have missing core conditions,
eight have extra core conditions, and eight have qualifier mismatches on
matching core conditions. For `euspa_t5`, the second certification
alternative disappears. For `hpc_p2`, the output changes both staff counts
and omits the experience threshold. For `hpc_eu_team`, the model invents
a data-location condition where the reference has no checkable expression.
For `ec_patch`, the model predicts a security-clearance condition instead
of the delivery deadline. These are observations against stored references,
not independent adjudications of the source documents.

## Split checks

The 22 reviewed excerpts stay together as development data. No subset of
these inspected examples is a fresh test set. The training corpus is
synthetic and must remain separately reported. V4 synthetic train metadata
has procedure IDs for 964 of 2,010 rows; the inherited rows lack procedure
IDs. A procedure-level independence claim for the full synthetic corpus
therefore remains unverified.

The local normalized eight-word screen found no shared shingles between
these 22 and V4 synthetic training. The historical synthetic validation
file shares shingles with `euspa_t5` in seven rows. The screen lowercases
and removes digits and punctuation, so matches require inspection and
absence of matches cannot prove independence. It does not establish
source-version or semantic independence.

Future real test candidates need separate named human review, source
provenance and procedure separation from development and any training
procedures. Preserve lot and version where available. Screening never
approves candidates or modifies review states.

## Reproduce

From the repository root, using the project Python environment

```sh
python scripts/audit_real_split.py --training data/finetune/v4/train.jsonl
python scripts/audit_real_split.py --training data/finetune/valid.jsonl
python scripts/compare_real_extraction.py \
  --candidate outputs/v3-real-eval-a66b56aa4b/predictions.jsonl \
  --candidate-label v3
```

The last command re-scores V3 against itself to verify archive compatibility.
For a matched comparison, use locally available pinned base weights and
both actual PEFT adapters

```sh
python scripts/evaluate_real_extraction.py --model /path/to/base-snapshot \
  --v3 /path/to/v3-adapter --v4 /path/to/v4-adapter --device mps \
  --out /path/to/new-evaluation-directory
python scripts/compare_real_extraction.py \
  --baseline /path/to/new-evaluation-directory/predictions.jsonl \
  --candidate /path/to/new-evaluation-directory/predictions.jsonl \
  --out /path/to/comparison.json
```

The evaluator uses one model, the same prompt and greedy decoding for all
three variants, and records adapter and data hashes. It requires installed
PyTorch, Transformers and PEFT and local weights. `--limit 1` is for
plumbing smoke tests only. The comparison rejects incomplete predictions,
duplicate IDs and mismatched reference provenance. Do not interpret a smoke
test as a V4 result. The archive and any new generated outputs should be
handled according to local data-sharing rules.

## Verification

The archived V3 re-score and split screen ran locally on 2026-12-17.
The trained V4 adapter was installed locally from the full archive and
evaluated on all 22 examples on MPS. The archive V3 and new V4 runs
record the same base revision, data hash, float16 MPS, greedy decoding,
and 320-token limit. The V3 weights hash matches the archived run.
Outputs are in the ignored local directory
`outputs/v4-real-eval-556b6cddf7/`.

| Metric | V3 | V4 |
|---|---:|---:|
| JSON validity | 1.0000 | 1.0000 |
| Schema validity | 0.8636 | 0.8182 |
| Exact match | 0.1818 | 0.2273 |
| Core condition F1 | 0.5909 | 0.5778 |
| Full atom F1 | 0.2273 | 0.2222 |
| Field F1 | 0.7273 | 0.6667 |
| Scope accuracy | 0.6818 | 0.6818 |
| Mandatory accuracy | 0.9091 | 0.9091 |

Only `ec_lang_b2` gained exact match. No previous exact match was lost.
The V4 result does not establish an improvement in core extraction.
The results are development measurements and require independent review.

The V3 and V4 full archives report the same synthetic test hash and
46 identical inputs and references, with identical base predictions.
Both use the same base revision, T4 NF4 and greedy 256-token decoding.
Re-scoring the archived fine-tuned outputs reproduced the reported
metrics. V3/V4 synthetic schema validity was 1.0000/0.9348, exact match
0.6957/0.7174, and core F1 0.9593/0.9531. Training differed in data
size, learning rate, accumulation and maximum sequence length.
Independent human review and phase validation remain pending.

A one-excerpt MPS plumbing smoke test completed using the same actual V3
adapter for both adapter slots. It produced three outputs and metrics.
The second slot is a duplicate V3 adapter and provides no V4 evidence.
The temporary output was kept outside the repository.
