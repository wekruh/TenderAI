# V5 exploratory error review, reserved proposals

This is a source-based diagnostic of 32 frozen V5 outputs against unreviewed
v4 proposals. It is not a human-adjudicated accuracy benchmark. The comparison
uses a heuristic mapping from proposal fields to V5 types, which is sometimes
not semantically valid. No source or frozen output was changed.

## Counts

The existing exploratory script found 32 schema-valid outputs, 27 non-null
expressions and 24 heuristic type agreements. Five expressions were null
(rows 1, 9, 21, 22 and 23). A manually selected seven-row numeric subset
matched five type/field/operator/value tuples. That check excludes scope,
qualifiers and other clauses. It cannot establish complete correctness.

## Per-source review

Row numbers follow the frozen v4 proposal order. Notes describe possible
extraction errors and limitations of the proposed reference. Reviewers should
check the full source section before adjudication.

| Row | Observation |
|---:|---|
| 1 | Null. Stable financial position and capacity are qualitative requirements. The legacy turnover type does not represent them well. |
| 2 | Threshold and period found. Average versus each-year turnover needs separate checking. |
| 3 | Five-year window captured, but projects count replaces comparable service experience. List evidence and requirement are distinct. |
| 4 | Two contracts found, five workers across contracts omitted. |
| 5 | Six count found, but the source asks for CVs of suitable candidates, not employed staff. |
| 6 | Conflict declaration or mitigation alternatives reduced to an exclusion declaration. |
| 7 | Amount and period found. Each-year and average interpretations differ. |
| 8 | Company service experience misclassified as staff experience. |
| 9 | Null for evidence references. References support the preceding experience requirement. |
| 10 | Five years found. Role must be verified from the previous page. |
| 11 | Two years found. Management role is inferred from surrounding context. |
| 12 | Two years found. Direction and training may require a different role or domain from row 11. |
| 13 | Amounts found, but OR lacks lot-specific conditions. |
| 14 | Two contracts found. One-year window and leading role lack clear source support. Source asks for two FTEs within six months. |
| 15 | Three years and contract manager found, with inconsistent team-composition type. |
| 16 | B2 English and role found. Evidence documents are separate. |
| 17 | B2 found, but role and lot-specific provider counts are incomplete. |
| 18 | SAL references do not establish verified clearance or exclusion declaration. Unsupported additions. |
| 19 | Non-exclusion declaration found. Signatures, dates and conditional subcontractor scope omitted. |
| 20 | Only two of several alternative proofs represented. Exclusion declaration is not equivalent to sworn declaration for legal capacity. |
| 21 | Null. Signed legal entity form and accompanying documents have no direct legacy field. |
| 22 | Null. Stable financial position has no faithful turnover equivalent. |
| 23 | Null. Conditional financial statement obligation omitted. |
| 24 | Five years found, but tenderer experience is classified as staff. Proposal also omits the separate defence knowledge requirement. |
| 25 | Amount and three closed financial years found. Source PDF has a continuous word split by text extraction. |
| 26 | Three projects and period found. Minimum value per project and all domain requirements are not fully represented. Leading role is unsupported. |
| 27 | One per field found, but three-year window is unsupported. Read with criterion 2.1 on the previous page. |
| 28 | English report drafting misclassified as staff B2 language. The source specifies two projects in three years. |
| 29 | Two and five years found, but activities and EUR 10,000 per activity omitted. Leading role unsupported. |
| 30 | Project and period found. Minimum value and legal scope need preservation. |
| 31 | Team counts found. Following role-specific qualifications remain separate. |
| 32 | Five years found. Expert 1 role omitted. Expert 2 is in the next clause. |

## Follow-up

Prioritize explicit representations of conditional evidence, per-lot
thresholds, role scope and qualitative requirements. Compare source-grounded
field extraction against these categories using independently adjudicated
references. Do not treat this diagnostic as proof that every mismatch is a
model error. Keep the 32 proposals evaluation-only and preserve the original
frozen references and source hashes.
