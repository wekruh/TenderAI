# Technical source review, 2026-12-16

This is an agent-performed technical inspection. It does not constitute
independent human approval. No requirements or review statuses were changed.

## Read-only checks

`python scripts/audit_source_mappings.py` checks the local SQLite database
in read-only mode against the source manifest and local PDFs.

- All 9 local PDF hashes matched the manifest. Six documents were present in
  the inspected database. Three manifest documents were absent from that DB.
- Of 20 requirement rows, 19 quotes matched their recorded page after text
  normalization. The remaining EACEA page 130 quote matched after removing
  punctuation and spacing, consistent with PDF extraction spacing.
- Four of six database documents had a procedure ID. Two did not. All six
  lacked lot and version values. Two EACEA requirement rows had no matching
  document-level procedure ID. The EACEA title page contains the procedure
  reference. ITO_RPA has no confirmed procedure reference.
- Five pairs shared the same document, page and normalized source text.
  These are separate stored rows and may affect counts. Their expressions
  can differ, so they should be reconciled with source review before merging.

## Meaning checks

The EuroHPC page 17 turnover excerpt includes both the two-year average and
latest-year alternatives. The `draft:hpc_f1` expression preserves the OR and
strict threshold. The older `hpc_f1` uses different fact keys and evaluated
as unknown with the current demo form.

The EuroHPC SV1 excerpt requires at least two separate environments in EU cloud
zones with failover. `draft:hpc_sv1` represents only EU data location and
cannot establish the complete criterion. Keep it provisional pending correction.

EUSPA T6 says exactly two projects in a leading role over the past three years.
Its draft uses a greater-than-or-equal count, which can accept more than two.
The expression needs review of exact count and qualifier enforcement.

EuroHPC P2 includes two developer roles and experience in managing related
projects in the EU and EFTA. The draft expression lacks the geographical
and project qualifiers. EACEA senior experience also has an exception in
the source text that the simple threshold does not represent.

## Next actions

Reconcile duplicate rows without overwriting review history. Verify missing
procedure, lot and version information against authoritative sources.
Correct or mark unknown the incomplete expressions before relying on them.
A human reviewer must independently approve changes and record decisions.

## Decision-engine reproduction

The following read-only checks were run against the local database. The engine
returned `satisfied` with `provisional: true` for SV1 when only
`data_location = EU` was supplied. This does not establish the required
separate environments or failover. EUSPA T6 also returned `satisfied` with
three similar projects despite the source specifying exactly two. EuroHPC P2
returned `satisfied` with generic staff count and experience facts, without
the two distinct roles or the geographical qualifiers.

These are false-positive risks in provisional results. The engine evaluates
the stored expression and does not verify that it fully represents the
source. Treat these statuses as unverified until expressions and qualifiers
are corrected and regression-tested. No review state was changed.

## Follow-up

The provisional-success behavior described above was corrected in the decision
engine. Stored expressions still require independent source review. See
[decision safety regression](DECISION-SAFETY-2026-12-16.md) for current results.
