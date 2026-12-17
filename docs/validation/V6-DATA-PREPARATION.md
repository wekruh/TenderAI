# V6 data preparation

## Scope

This is a source audit and a proposed partition, not a labelled training set.
No labels were generated or approved and no training was run. PDF text and
the detailed audit remain local. The source collector's manifests preserve
the URLs, hashes, page selections and procedure reference basis.

## Method

`scripts/prepare_v6_splits.py` checks PDF SHA-256, selected page bounds,
nonempty extracted text, declared language, rights and procedure metadata.
It screens against the historical real development excerpts and the V4
synthetic splits separately. Repeated development exports are deduplicated
by ID, provenance and normalized text. Missing metadata remains unknown.

Documents sharing a procedure or PDF hash stay together. Selected evidence
pages also link documents when at least eight five-word shingles match and
the intersection covers at least 80% of the smaller shingle set. Development
and historical overlaps quarantine the whole connected group. Common
boilerplate can overlink procedures. This screen cannot establish complete
independence, especially for unselected pages, paraphrases and historical
rows without procedure IDs. PDF extraction can be affected by fonts.
All nine legacy PDFs are excluded from tentative partitions because they
were previously available to the project.

Groups without blocking reasons receive a deterministic proposed split.
Rights-pending groups may receive a tentative planning partition but remain
quarantined. Group hashes are ranked using a fixed seed string, with roughly
70/15/15 allocation. Small group counts cause rounding. The partition can
change if the corpus or group links change. Recheck before any use.

## Observed results

The local combined manifest contained 31 collected and nine legacy records,
with 40 distinct PDF hashes. Its SHA-256 was
`36957aeb8082b5a8fbc7511710af6dd4fe201d44865ddf93dc6d1894ba5a6b0`.
The audit screened 22 distinct real development excerpts from 40 input
rows and 2,102 historical synthetic rows. It identified 132 near-duplicate
page pairs. Seven records matched development provenance and eight matched
development text. Two records lacked evidence pages and one lacked a
confirmed English language and procedure.

All 40 records had unconfirmed reuse rights and remain quarantined.
Fifteen groups received tentative planning partitions, comprising 11 train,
two validation and two test groups. Twenty-three records received no tentative
partition due to other blocking reasons, including all nine legacy PDFs.
No group is training-approved. No procedure, PDF hash or connected group
has mixed partitions.
Rights, source/version/lot relationships, page evidence and independent
human labels must be verified before any training or evaluation use.
The old development excerpts cannot serve as an independent final test.

## Reproduction

Run from the repository root with Python and pypdf installed. Combine the
collector's current `manifest.jsonl` and `legacy-manifest.jsonl` as UTF-8
JSONL without changing records. The combined file and output used here
are `%LOCALAPPDATA%/TenderAI-v6-sources/combined-manifest-v2.jsonl` and
`combined-split-audit-legacy-excluded.json` in the same directory.

```powershell
python scripts/prepare_v6_splits.py --manifest PATH_TO_COMBINED_MANIFEST --out NEW_LOCAL_REPORT
python -m unittest discover -s tests -p test_prepare_v6_splits.py -v
```

The audit exited successfully and the three unit tests passed. The PDF
parser reported missing optional fontTools for some fonts. Inspect source
pages manually where text extraction is uncertain. The report is created
exclusively at a new path to avoid overwriting evidence.
