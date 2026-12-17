# Colab QA with local retrieval

## Scope and results

The local Apple MPS comparison ran the base and Colab QA adapter on the same
15 public evaluation questions (D01–D13, X01, X02). Both received the same
focused hybrid retrieval results, scoped by the case's known procedure IDs,
without reranking. Retrieval and generation are evaluated together, although
procedure IDs are provided by the evaluation cases. This is exploratory work
on the existing evaluation set.

| Measure | Base | QA adapter |
| --- | --- | --- |
| All gold pages retrieved | 9/15 | 9/15 |
| Exact cited page set | 8/15 | 5/15 |
| Parseable JSON answer/citations | 14/15 | 15/15 |

Citation sets and JSON validity do not measure semantic correctness. The
adapter sometimes said insufficient evidence despite a retrieved gold page
(D02, D04, D09). D03 generated an unrelated synthetic company name. D06
retrieved the wrong source page and both models answered incorrectly.

Raw results are in `results/local_grounding_check/colab_qa_retrieval_mps.json`.
An earlier CPU run was interrupted during a low-disk-space condition. Its
partial outputs remain in `colab_qa_retrieval.json` and are excluded from the
table above. Only temporary copies created by these runs were removed.

## Experimental comparison

`core/generation/scoped_qa.py` splits explicit English comparisons into
procedure-specific queries, ranks short passages from the matching procedure,
and retains document/page provenance. If the adapter produces insufficient
evidence or unusable citations, it tries the base model and marks the output
for review. Every output still requires review. The helper is experimental and
is not enabled in the application.

On X02, both turnover thresholds and the EuroHPC alternatives were correctly
reported with separate citations. On X01, the EuroHPC fallback omitted the
minimum one project and three-year window. The source passage is retained for
review. EUSPA's returned passage is on page 51, while the evaluation gold is
page 41, so document version and criterion attribution need checking.
The method has not established reliable multi-document accuracy.

Results are in `results/local_grounding_check/colab_qa_comparisons.json`.
Retrieval diagnostics are in `colab_qa_retrieval_diagnostic.json`.

## Reproduction

- `./.venv/bin/python scripts/evaluate_colab_qa_retrieval.py --output results/local_grounding_check/colab_qa_retrieval_mps.json`
  resumes an existing output. Use a new output path for a fresh run.
- `./.venv/bin/python scripts/check_colab_qa_comparisons.py`
- `./.venv/bin/python scripts/diagnose_comparison_retrieval.py`
- `./.venv/bin/python -m unittest discover -s tests -v` passed 152 tests.
- `./.venv/bin/python scripts/validate_tasks.py` reported zero errors.

The existing extraction adapter, application defaults and main branch were
preserved. Next work is retrieval and source-version validation, followed by
a larger independent evaluation before deciding on additional training.
