# Database and data contracts

The canonical DDL is [`database/schema.sql`](../database/schema.sql); `database/store.py` adds review, page and chunk tables at initialization. Default DB: `data/processed/tenderai.sqlite`, ignored by Git. Each collaborator has a separate local DB.

| Table | Key and role | Caveat |
|---|---|---|
| `procedures` | `id`; procurement procedure | Some TED records have no procedure ID. |
| `notices` | publication `id`; optional procedure FK, publication date, form type, raw JSON | An announcement, award or modification is not automatically a unique opportunity. |
| `lots` | `(procedure_id,id)` composite key | Lot links are incomplete; never infer one from a notice alone. |
| `documents` | SHA-256 `id`; optional procedure/lot, URL, version, date, pages, verification | `procedure_matched_lot_unverified` is not full lot verification. |
| `requirements` | `id`, procedure/document/optional lot, source page and text, target, mandatory status, `expression_json`, review state | Five seeded examples are partial, not complete human-approved tender requirements. |
| `companies`, `scenarios` | ID, profile/scenario JSON, synthetic flag or cost | Current JSON is an experimental interface; scenario results are not audited eligibility. |
| `review_candidates`, `review_events` | candidate ID; human review status and append-only review event | Export/import is manual and reviewer identity is not authenticated. |
| `pages`, `chunks` | document ID + page; chunk ID, strategy and parent | Parent is currently an entire PDF page, not a verified semantic section. |

`database/requirement.schema.json` is a minimal schema, not a complete validator for the rule language. It allows `unreviewed`, `machine_extracted` and `human_verified` requirement states; `machine_extracted` does not mean a person reviewed the row. `requirements.metadata_json` holds optional importer/provenance metadata (including AI draft labels) and is added to older databases by `database.store.initialize`. Real data, version and source checks require more work. `database/store.py` uses parameterized SQL, foreign keys and transactions. Bootstrap preserves existing notice/review files and inserts candidate rows without overwriting existing decisions; consult the code before changing this behavior.

## Rule facts and expressions

`core/decision_engine/validated.py` expects facts as objects, not raw booleans. Example:

```json
{"annual_turnover": {"value": 700000, "currency": "EUR", "unit": "year", "target": "company"}}
```

A corresponding expression can be `{"op":"gt","field":"annual_turnover","value":650000,"currency":"EUR","unit":"year","target":"company"}`. `and`/`or` use an `args` list; `eq`, `contains`, `ge`, `gt`, `le`, `lt` are supported. Different currency/unit/target, missing fields or scope mismatch produce `unknown`; no currency conversion is performed. `valid_at` requires fact `valid_from` and `valid_until` ISO dates. Equivalent evidence is an explicit OR branch established by the source, not a global synonym. `assess_requirement` requires document ID, page and original text and reports provisional status unless marked `human_verified`; it does not authenticate the evidence itself.
