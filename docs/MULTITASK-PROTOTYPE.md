# Multi-task candidate prototype

The CPU-only generator in `finetune.multitask_prototype` derives candidate
tasks from the frozen V5 synthetic training split. It does not read validation,
test, real or V8 partial records. The input hash is checked with normalized line
endings. No training or model evaluation is performed.

## Outputs

Each candidate retains a source ID, excerpt, task name and unapproved status.
Classification inherits the existing type, scope and mandatory labels. Value-span
tasks point to a unique literal value in the text. Atom tasks retain the original
condition, including qualifiers, with that value anchor. Composition tasks preserve
the original logical expression in V2 and add source references when every atom
has a literal value anchor. Missing or repeated values cause abstention for
the affected tasks. Null expressions do not generate negative labels.

Literal matching does not establish that a value belongs to the intended field,
operator, role or period. Those labels are inherited from synthetic annotations.
The context reference is the full excerpt, and the value reference is only a
literal anchor. Neither constitutes independent entailment verification.
The prototype adds no inferred exceptions or missing labels. All outputs remain
unapproved candidates. Group by source ID and template family before any future
split or experiment to prevent related tasks and templates crossing partitions.

## Observed counts and verification

The 2,010 source rows yield 2,010 classification, 1,630 value-span, 1,630 atom
and 1,329 composition candidates. These are task counts, not independent examples.
Run `python -m unittest tests.test_multitask_prototype -v` to check deterministic
counts, literal spans, logic, provenance, abstention and rejection of real rows.
The prototype has no training entry point and changes no application defaults.
