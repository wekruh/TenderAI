# Focused retrieval diagnostic

The original local QA harness called `Search.search` without `focus`, whose
function default is `False`. The Streamlit search UI defaults to hybrid search,
parent context and page focus enabled, with reranking disabled. It passes the
focus setting explicitly. The two configurations should be reported separately.

For demo-08, the PDF's SHA-256 matched its recorded source hash. Page 56 contains
the tenderer's relevant experience requirement, including five years in the last
ten for guarding, security and safety monitoring services. Page 23, retrieved
first by the original harness, describes experience of individual guards and
security personnel. These refer to different entities. The reference was left
unchanged.

A CPU-only diagnostic applied the existing `focused_candidates` page-window
ranking to the scoped SQLite pages and chunks, without dense candidates or
cross-encoder scores. In question order, the first reference-page ranks were
1, 1, 1, 1, 1, 3, 2, 2, 1 and 1. This proxy ranked demo-08 page 56 first.
The actual hybrid focused pipeline can differ because it also has dense and
BM25 candidates. The diagnostic is not an end-to-end result or an independent
accuracy estimate. Compare the unchanged baseline and focused variant using
the same questions, scope, k and reranking setting before drawing conclusions.
