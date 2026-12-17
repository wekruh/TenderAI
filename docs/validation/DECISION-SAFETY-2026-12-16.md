# Decision safety regression — 2026-12-16

## Findings and changes

The prior technical source inspection found that incomplete draft expressions
could return satisfied, repeated excerpts could be counted twice, and source
scope or qualifiers could be lost. See [source review](SOURCE-REVIEW-2026-12-16.md).

- Only human-verified source expressions can produce a definitive criterion
  result. Draft calculations are separately labelled and excluded from counts.
- Repeated excerpts at the same document, page, version, procedure and lot are
  grouped. Different expressions in a group remain visible and block a result.
- Missing or mismatched document scope and missing fact qualifiers remain unknown.
- Conflicting scalar scenario values remain unknown in the combined scenario.
  Nested expressions retain hypothetical fact provenance.
- No stored source text, review status or human approval was changed.

## Checks performed

- `python -m unittest discover -s tests` — 135 tests passed.
- `python scripts/validate_tasks.py` — 38 tasks, 14 requirements, 0 errors.
- `python scripts/validate_eval.py --strict` — 30 cases and 22 PDF quotes checked.
- `python scripts/check_decision_safety.py` — read-only local DB check passed.
  20 stored rows became 15 groups, including 5 conflicting groups. All rows
  remain machine-extracted or partially reviewed. SV1, EUSPA T6 and P2 remain
  unknown; the test scenario produced zero newly satisfied criteria.
- A headless Chrome walkthrough used a temporary database and index copy.
  EuroHPC displayed 10 unknown criteria and zero newly satisfied criteria
  after a hypothetical turnover change. No browser page errors were observed.

## Limits

These checks do not validate the meaning of all source expressions. Five
conflicting groups need reconciliation, and document lot/version metadata
remains incomplete. Human review of source text, qualifiers and scope is
required before relying on definitive results. The browser check covers one
procedure and synthetic company facts. Independent phase and final validation
remain open.
