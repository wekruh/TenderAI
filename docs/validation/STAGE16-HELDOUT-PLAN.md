# Stage 16 held-out evaluation plan

Stage 15 is development data. Keep its scores separate from future evaluation.

## Inventory before selection

Inventory existing local, rights-cleared sources by document hash, procedure ID,
lot, version, provenance and source location. Exclude all procedures used in
prior development, tuning, training or evaluation. Group amendments, duplicate
hashes and related templates together. Record unknown procedure IDs and rights
as exclusions until resolved. No new documents are acquired by this plan.

## Frozen protocol

1. Select unseen procedure groups before writing questions. Record the inventory,
   exclusions, hashes and split locally. If none qualify, report blocked.
2. Have independent reviewers prepare and adjudicate questions, answers, exact
   supporting spans, physical pages and unanswerable cases. Keep references
   inaccessible to prediction code. Include ambiguous fields and multi-part
   conditions as separate strata.
3. Freeze code and thresholds before running four paired arms on identical
   inputs. Record answer correctness, quote entailment, citation completeness,
   page accuracy, abstention and false answers. Score acceptable alternative
   evidence through independent adjudication.
4. Report per-procedure counts and coverage versus error, including unanswerable
   cases. Retain disputed labels separately. Do not tune on the held-out set.
5. Keep raw records local. Publish aggregate results only after rights and
   independent review. A small sample cannot establish broad generalization.

## Current inventory

Stage 15 contains ten source documents and 100 development questions. Earlier
Stage 12–14 evaluations and the V10 holdout/pilot artifacts also constitute
prior exposure. The local V6 source inventory includes quarantined documents
with unconfirmed reuse rights. The reserved evaluation proposals cover five
procedures with unresolved document-specific rights and human review.
See the reserved source audit for its exclusions and overlap warnings.

No candidate is certified as a fresh, procedure-disjoint held-out test by
this inventory. A complete cross-archive procedure and related-template
comparison, rights clearance and independent review remain necessary. Do not
reuse these candidates as a claimed independent test.
