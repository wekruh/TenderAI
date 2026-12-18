# Extraction schema V2

This module is opt-in. Existing V1 prompts, evaluation, storage and training are unchanged.
Validation checks structure, types and reference integrity. It does not verify source
entailment, rights, human review or eligibility.

## Interface

`finetune.schema_v2.validate_target_v2(obj)` returns a list of errors.
`from_v1(obj, provenance=None)` converts a valid V1 record and raises on unsupported
representations. `to_v1(obj)` raises if information would be lost. In particular,
provenance, new qualifiers, conditional expressions and unsupported status cannot
be silently dropped. An unqualified V1 null expression becomes unknown.

The envelope contains version 2, type, scope, mandatory, status, expression and
provenance. Status is supported, unknown or unsupported. The last two require a
null expression. Supported describes the representation, and confers no approval.
Missing qualifiers mean unknown. Source records contain id, source, procedure,
lot, version, page and quote. Unknown source details are null. Atoms reference
source IDs through their evidence list. V1 conversion has no evidence references
unless provided separately; source verification remains a separate step.

Atoms contain op, field, value, qualifiers and evidence. Qualifiers include role,
expertise, domain, geography, lot, period, period_basis, per_period and obligation,
alongside V1 qualifiers. Alternatives and cumulative requirements use or and and.
Negation uses not with arg. A conditional uses if with condition, then and optional
else. An exception uses exception with rule and unless. Preserve ambiguous
conditions as unknown or unsupported until their meaning can be established.
Multiple lots or geographical alternatives can be expressed as separate atoms
under or. A condition applicable to every listed period requires explicit evidence
for per_period.

## Verification

Run `python -m unittest tests.test_schema_v2 -v`. Tests cover nested logic,
qualifiers, V1 round trips, lossy downgrade rejection, invalid evidence references,
invalid values and attempted approval fields. This schema is not integrated with
the decision engine and does not establish complete eligibility.
