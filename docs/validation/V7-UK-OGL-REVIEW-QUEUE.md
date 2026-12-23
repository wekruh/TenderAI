# UK procurement review queue

## Result

The local review queue contains 172 unique snippets from 172 Find a Tender
OCIDs. Of these, 17 procedures are reserved for diagnostic review and 155
remain unassigned. All records are unreviewed and have
`training_approved=false`. The 208 proposed conditions are partial suggestions.
They cannot establish eligibility or complete a procurement assessment.

The queue is stored outside Git at
`%LOCALAPPDATA%/TenderAI-v7-data/uk-structured-review-ready.jsonl`.
Its SHA-256 is
`31985949eb10203947d6ebe58dbbbca4889548fc2b1b4589138371f08950a9b5`.

## Provenance and rights

The UK Cabinet Office publishes Find a Tender data under the Open Government
Licence v3.0 according to the [OCP registry](https://data.open-contracting.org/en/publication/41).
The [UK publication policy](https://www.gov.uk/government/publications/open-contracting)
and [licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)
provide the attribution and reuse terms. Contains public sector information
licensed under the Open Government Licence v3.0. Personal data and third-party
rights are excluded from the licence. Check individual content before reuse.

The collector streamed the OCP 2021–2025 compiled releases. Each record keeps
the archive URL, one-based line, raw line hash, OCID, compiled release ID and
date, JSON pointer, and licence reference. No raw archive is committed.
The source does not provide PDF pages, so the page field is null. Text
screening removes common contact, person-name and domain patterns. It cannot
guarantee that all personal information or third-party material is absent.

## Checks and limitations

The original 186 rows passed source hash, identity and pointer checks. The
process audit found no exact identifier matches to the supplied exclusion
manifest. It flagged two same-buyer/title groups. Removing those groups and
repeated text left 172 rows. Different OCIDs can still describe the same
procurement. Review related processes and identifiers before assigning splits.

An independent blind sample covered 20 original procedures across five years.
Fifteen had at least one identical expression leaf in both sets of suggestions.
This is a limited overlap measure, not a correctness score. Three sampled
procedures were removed during deduplication. The sample highlighted missing
turnover clauses, contract-value qualifiers and other conditions. Current-ratio
periods, insurance timing and limits, and project similarity or references
require source review. Some qualifiers cannot be represented by the schema.
Every suggestion therefore retains `context_review_required=true`.

## V8 decision

Keep these records in the review queue. Defer real-data training until human
review confirms rights, source context, complete expressions and procedure
grouping. Keep diagnostic procedures excluded from any future training or
checkpoint selection. The queue does not provide 172 approved examples.

## Reproduction

Run `python -m unittest tests.test_uk_review_queue -v` for offline checks.
The collection, source audit and finalization commands are available with
`--help` in `scripts.collect_uk_structured_queue`,
`scripts.audit_uk_processes` and `scripts.finalize_uk_review_queue`.
Use a new output path outside the checkout. The collector requires the prior
procedure manifests as exclusions. The finalizer requires the audited input,
audit report and independent sample allocation.

The full regression run passed 345 tests with six skipped using
`PYTHONUTF8=1`. The first Windows run used the default code page and had two
Unicode decoding errors in existing tests. `python scripts/validate_tasks.py`
reported zero errors. The finalizer reproduced the queue hash byte for byte.
