# V10 public-source QA preparation

The [source catalog](../V10_SOURCE_CATALOG.json) pins the official EUSPA PDF
versions and SHA-256 hashes. The [EUSPA copyright notice](https://www.euspa.europa.eu/copyright-notice)
permits reuse with © EUSPA 2026 attribution unless otherwise stated. Third-party
material, logos and trademarks are excluded. OP/17/23 was excluded because its
PDF states “All rights reserved”. Review the actual document and its notices
before adding any new source. Only public administrative text is in scope.

The pilot uses OP/29/24, OP/12/23, OP/20/24 and OP/33/24 for training and
OP/18/24 for validation. The separately reserved BUDG, EC and EFSA procedures
and prior 110-question procedures are excluded. OP/01/23 and OP/06/23 are
catalogued for possible future use, with no pilot training rows. The pilot-v4
snapshot contains 111 training rows, including 12 page-scoped unanswerables,
and 12 validation rows. It remains unreviewed. The local files, source PDFs and
their hashes are outside Git. Earlier pilot versions were preserved.

## Reproduce the checks

Fetch the pinned documents into an external directory with
`python -m scripts.assemble_v10_sources fetch --documents <external-directory>`.
Prepare independently authored JSONL seeds outside the repository. Each seed
contains `source_key`, `id`, `question`, `answer`, `evidence_quote`, `page`,
`answerable` and `split`. Page numbers are physical and one-based. Optional
`lot` and `version` preserve narrower source scope. An unanswerable seed has
an empty answer and quote and refers to the supplied page only.

Run `python -m scripts.assemble_v10_sources assemble --documents <external-directory> --seeds <seed-file> --output <new-external-directory>`.
The assembler pins PDF hashes, adds provenance and invokes the V10 CPU checks.
It refuses existing output directories. The output is unreviewed and its hash
manifest does not confer permission to train. A separate review must verify
question scope, full conditions, source/version, quotation relevance, negative
answerability and procedure separation. Do not train on a failed review.

The automated checks verify exact source spans and split consistency. They do
not establish semantic correctness. Pilot questions were drafted from public
pages and independently inspected for problematic spans. Several table-heavy
or ambiguous rows and cross-split quotation collisions were removed during
review. This is a bounded pilot, not a 500–1,000-example approved corpus.

## Expansion status

An additional 80 draft candidates were source-located outside Git. OP/06/23
accounts for 28, OP/01/23 for 30, and OP/19/26 for 22. Exact normalized
document/quotation pairs are distinct from the pilot and each other. This does
not establish semantic novelty or correctness. The OP/19/26 drafts cover
administrative requirements only and use the public specification with SHA-256
`2fbf7102bc37f52dd7da8cfc7ab339efbc39a8e077831739f609ebc57caec15e`.
Its source has not been added to the pinned catalog. These drafts require
independent semantic and permission review before any versioned assembly.
They are excluded from the pilot and have not been authorized for training.
The 500–1,000-example target remains unmet. No generated variants were counted
as verified examples.
