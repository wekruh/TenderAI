# EVAL-004 integrated evaluation evidence

Prepared 2026-12-16 for review. This inventory combines component results
with one real-model browser walkthrough. It does not establish independent
end-to-end correctness across all cases.

## Coverage

The strict case validator passed 30 named-human-reviewed cases, with 22
matching PDF quotes. The case set includes 9 structured cases, 4 multi-source
cases, a scope case and an insufficient-evidence case. The validator
recomputes deterministic checks and checks source quotes. Those checks validate
references and rules, not every generated answer.

Run 2 recorded 19 retrieval questions and 20 generation questions per
configuration. The retrieval and prompt comparisons are in
`results/run2/rag/summary.md` and
`results/run2/rag/generation_rescored.json`. The fine-tuning comparison
on 22 real excerpts is in `results/run2/finetune/comparison.md`.

## Representative observations

- D09, scoped advanced: the saved answer identifies five years managing
  related projects in the EU and EFTA. The reference and answer agree on
  these points. The re-scored citation matches a gold page.
- D06, scoped advanced: the saved output gives 19 contracts for a question
  about a EUR 70 million average-turnover threshold. The answer is incorrect
  and the saved output failed JSON parsing.
- D08, scoped advanced: the saved answer gives three forms while the
  reference requires a minimum of three and a maximum of five. This omits
  the upper bound and the original raw JSON is malformed.
- I01, scoped advanced: the saved output declines to specify a winner.
  The reference says the available evidence does not identify a winner.

These observations are from saved model outputs and the case references.
They have not been independently human-scored. Token overlap and citation
matches cannot determine semantic correctness.

## Integrated walkthrough

The real Streamlit, SQLite, Chroma and local Qwen workflow was exercised
against EuroHPC using a synthetic company. One examined criterion changed
under the hypothetical scenario and eleven remained unknown. The generated
answer cited the threshold but omitted the alternative periods. See
[the browser evidence](UI-002-local-demo.md) and
[the prompt comparison](PROMPT-local.md).

## Remaining review

An independent reviewer should sample successes and failures, verify
citation entailment and missing alternatives, inspect the scope and source
mappings, and exercise the complete workflow on additional cases. Record
reviewer decisions and any corrective tasks before closing EVAL-004 or
approving phase 07.
