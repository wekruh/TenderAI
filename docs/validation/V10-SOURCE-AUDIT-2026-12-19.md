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

Two further public BEREC specifications were inspected for candidate expansion.
The [BEREC legal notice](https://www.berec.europa.eu/en/legal-notice) permits
reuse with attribution unless a document states otherwise. Exclude logos and
third-party material. The
[parking specification](https://www.berec.europa.eu/sites/default/files/files/document_register_store/2020/7/Annex%20I%20-%20Tender%20Specifications%20BEREC%20Parking.pdf)
(BEREC/2020/09/OT, SHA-256
`09a2f844bbab41b9707d465a53d6b57ff5d0a0566f7415618a96e81773e3a16f`)
and [event management specification](https://www.berec.europa.eu/sites/default/files/files/document_register_store/2019/10/newnode/Annex%20I_Tender%20Specifications_professional%20event%20management.pdf)
(BEREC/2019/05/OT, SHA-256
`80fe7e4102261b33b55d2f85c2b8413af19c37b99667eb5f40d7c6943863009b`)
had no explicit copyright restriction found in extracted text. The external
draft set contains 17 source-located candidates after removing generic or
overlapping questions. Exact-span and lexical checks passed. Semantic and
permission review remain pending, and these documents are not in the pinned
assembler catalog. No additional rows were admitted to the pilot.
