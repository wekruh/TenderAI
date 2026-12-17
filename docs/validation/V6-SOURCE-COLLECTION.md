# V6 source collection

## Collection results

Collected 31 candidate English tender PDFs with distinct printed procedure
references from official EU domains. The local manifest is
`%LOCALAPPDATA%/TenderAI-v6-sources/manifest.jsonl`. Each row records the
original URL, SHA-256, absolute local path, page count, printed procedure
reference and 1-based pages with capacity/experience cues and obligation
language. These are candidate pages, not approved annotations. The corpus
must pass the separate deduplication and procedure split checks.

The selected sources comprise 14 Commission portal downloads, five FRA
documents, three EUSPA documents and nine from EBA, CEPOL, SRB, BEREC,
eu-LISA, OLAF, ENISA, EEAS and EIT domains. Portal hosting does not establish
the author or reuse rights. The collector initially retrieved additional
versions and unrelated documents. We excluded duplicates, previously used
procedures, sources without substantive cue pages and ambiguous references.
The selection includes older procedures and is not representative of all
EU procurement. Some filenames identify a draft or corrigendum. Confirm
the applicable version before annotating.

The separate `legacy-manifest.jsonl` records the nine existing project
PDFs. Two EuroHPC parts share a procedure. The unlinked Turkish ITO file
is not an English candidate. These files must not be counted as new.

## Access and rights

Public download and matching hashes establish availability and byte
identity. They do not establish blanket permission for model training,
redistribution or third-party content. Rights remain `unknown` in the
manifest. No PDF or generated annotations are committed.

The [Commission legal notice](https://commission.europa.eu/legal-notice_en)
describes CC BY 4.0 for EU-owned website content unless otherwise stated,
with attribution and indication of changes. It excludes certain third-party
and industrial property. The [EFSA notice](https://www.efsa.europa.eu/en/legalnotice)
requires attribution and allows document-specific conditions.
The [EUSPA notice](https://www.euspa.europa.eu/copyright-notice) permits
reuse subject to attribution and excludes third-party rights and logos.
The [EBA notice](https://eba.europa.eu/find-out-about-us/legal-notice)
permits reproduction with attribution unless otherwise stated.
The [Eurofound notice](https://www.eurofound.europa.eu/file/pages/legal-information)
requires attribution and preservation of meaning.
The [ECHA notice](https://echa.europa.eu/legal-notice) excludes third-party
content and substantial database parts. Check the individual document
notices and the relevant agency terms before approving any training or
distribution. These website notices provide context only.

## Reproduction and limits

`scripts/collect_v6_sources.py --urls <official-urls.json> --out <local-dir>`
downloads bounded PDFs and records hashes and candidate pages. The local
candidate lists and selection manifest retain the URLs used. The collector
rejects non-EU domains and non-PDF responses. Some portals returned HTTP 403
or HTML instead of PDFs. We used indexed official documents where direct
downloads succeeded. Text extraction may lose layout or table context.
No source has been human-reviewed by this process.

Official discovery references include the
[EU funding and tenders portal](https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/home)
and [TED search documentation](https://docs.ted.europa.eu/api/latest/search.html).
TED notices are discovery records and do not substitute for specification
documents. Keep procedure, lot, version, page and source links with any
future labels. Preserve uncertainty and record independent review.
