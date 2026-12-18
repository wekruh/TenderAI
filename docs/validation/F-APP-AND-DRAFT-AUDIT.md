# Experimental F in the application and draft evidence audit

The extraction page offers an opt-in two-stage constrained mode. It requires a
loaded adapter and the optional xgrammar dependency. The existing default is
unchanged. The first stage admits only verbatim spans from the supplied excerpt.
The second retains the full excerpt and applies the schema constraint. A
truncated or malformed JSON result is rejected. The existing source checks and
provisional decision path remain in place. A schema-valid output does not
establish semantic correctness or human review.

The combined backend smoke used one real 68-page PDF, 271 indexed chunks,
CPU MiniLM embeddings and Chroma hybrid retrieval. The answer guard cited
the reference page and an additional page. The NF4 V5 adapter produced a
schema-valid F output. With missing company facts and unreviewed source
meaning, assessment and Growth remained unknown. This was a backend smoke,
with reranking disabled, and does not establish full browser or semantic
accuracy. The first run hit a Windows Chroma temporary-file cleanup error.
The retry completed with cleanup tolerance, which can leave temporary files.
The ordinary UI tests exercise the opt-in controls separately.

## Draft evidence checks

`python scripts/audit_draft_evidence.py --input <local-drafts> --output <new-local-report>`
checked 95 unreviewed drafts against PDF hashes, page text and schema. All 95
had unknown rights and need human semantic review. 89 had unresolved
expressions. Five numeric values could not be found verbatim in the excerpt.
These flags can include spelled-out numbers and formatting differences.
The checks do not establish correct scope, operators, exceptions or eligibility.
No labels were approved or exported for training.

Prioritize resolving rights and reviewing the six structured drafts before
expanding the candidate set. Compare model-generated candidates with source
passages and keep procedure groups separate. A V7 training decision needs
usable reviewed data and an independent evaluation set.
