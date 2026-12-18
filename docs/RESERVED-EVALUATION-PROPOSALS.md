# Reserved evaluation proposals

The local proposal builder creates quarantined, source-linked evaluation
candidates. It never invokes a model or approves a record. Source PDFs,
annotations and review sheets remain outside Git. The frozen proposal hash
and separate review sheet identify the exact material being reviewed.

Run from the repository root in an environment with pypdf installed.
Supply the local paths for the reserved source manifest, source directory,
manual specification file and a new output directory outside the repository.
The optional `--prior-screen` accepts previously viewed JSONL with a text field.

```text
python scripts/build_reserved_eval_candidates.py --spec SPEC.json --manifest MANIFEST.json --sources PDF_DIRECTORY --prior-screen PRIOR.jsonl --output NEW_LOCAL_DIRECTORY
```

Each specification contains filename, one-based page, exact normalized start
and end strings, field, operator, proposed value and notes. The builder checks
the PDF hash and extracts the passage from its page. The source hash identifies
the document version. Unknown lot information remains null.

## Review rubric

Review the excerpt against the source page and surrounding section. Check the
actor, requirement versus evidence or award criterion, modality, numeric
operator, unit, period, scope, lot, alternatives and exceptions. Mark ambiguous
or context-dependent cases for correction or exclusion. Record the reviewer,
date and correction in the separate CSV. Check reuse terms and third-party
material separately. A completed CSV does not automatically approve records.

After genuine independent review, freeze a new reviewed artifact with its
provenance before any model scoring. Score only reviewed, rights-cleared items.
Group related procedures and repeated templates when reporting results. The
five-word overlap screen is a lexical warning and cannot rule out semantic
leakage or prior exposure. Do not use the reserved proposals for training.

## Verification

`python -m unittest tests.test_reserved_eval_candidates -v` checks source
hash enforcement, overlap flags and quarantine defaults. The builder refuses
to overwrite an existing output directory.
