# Semantic draft review

The 95 broad candidates were read in a second AI-assisted semantic pass.
This pass is a set of suggestions, with no human approval. It produced
11 structured proposals, 53 context-dependent or incomplete excerpts,
and 31 administrative or irrelevant excerpts for the current target.
The categories are provisional. All 95 remain unreviewed and ineligible
for training or evaluation.

The pass removed partial targets that omitted per-lot or project qualifiers.
It added suggestions for explicit insurance coverage, project counts and
declaration requirements. Examples involving a percentage of contract value,
any two of five years, or conditional subcontractor obligations remain
unresolved. The schema may need richer representations for such cases.

The local queue is
`%LOCALAPPDATA%/TenderAI-v6-sources/semantic-drafts-prioritized-day.jsonl`.
The separate AI proposal file is `semantic-proposals-day.jsonl` in the
same directory. The proposal script binds each suggestion to the excerpt
hash. The source check verified 95 excerpts across 17 PDFs, their hashes
and page bounds, and schema validity. The existing similarity screen
found zero cross-partition overlaps at its threshold. This does not
establish semantic independence or label correctness.

Run the checks with

```text
python -m scripts.apply_draft_proposals --input INPUT --proposals PROPOSALS --out NEW_LOCAL_OUTPUT
python -m scripts.validate_refined_v6_drafts NEW_LOCAL_OUTPUT
python -m unittest discover -s tests -p test_draft_proposals.py -v
```

The review UI accepts the output queue. Its decisions remain separate
from these AI suggestions. Document rights are still unknown.
The output places proposed structured conditions first, followed by
context-dependent excerpts and noise. Reviewers can inspect every item.

## Additional sources

The UK government states that Find a Tender notice data is available
under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
See the [publication guidance](https://www.gov.uk/government/publications/procurement-act-2023-short-guides/buyers-and-suppliers-how-to-use-the-central-digital-platform-the-enhanced-find-a-tender-service-html)
and [API description](https://www.gov.uk/government/publications/open-contracting).
The bounded API sample covered 581 releases and 503 processes and found
one nonempty publisher selection-criteria entry. Its category is supplied
by the publisher, but it has no verified target in our schema. Third-party
material and personal information require separate checks.

[TED ESPD selection criteria](https://docs.ted.europa.eu/ESPD-EDM/latest/technical/tech_selection_criteria.html)
provide a useful structured vocabulary, including lot references.
Actual notice coverage and document rights still require verification.
The [OCDS publishing guidance](https://standard.open-contracting.org/latest/en/guidance/publish/)
explains the need for publisher-specific reuse information.
The [OIE4PA dataset](https://zenodo.org/records/8331106) contains
Italian annotated triples, with no confirmed applicable dataset license
in the record. None of these sources established 50–100 reviewed
English examples compatible with the project schema.
