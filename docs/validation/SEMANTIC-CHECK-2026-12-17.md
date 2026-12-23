# Local semantic answer check

Technical inspection of nine public evaluation questions. The base model was
used for RAG generation, with the adapter off. This is an exploratory sample,
not independent human approval or a representative accuracy estimate.

Original outputs: `results/local_grounding_check/e2e.json` and
`results/local_grounding_check/semantic_new.json`. The second run used
`./.venv/bin/python scripts/check_grounded_answers.py --cases D07 D10 D12 X02 --output results/local_grounding_check/semantic_new.json`.

| Case | Inspection against source |
| --- | --- |
| D02 | EUR 650,000 is the threshold, but the answer omits the two alternative time windows and cites page 48 instead of page 17. |
| D05 | 2 is correct, but the leading role, successful production implementation and three-year period are omitted (EUSPA page 41). |
| D06 | 19 does not answer the turnover question. BUDG page 21 requires an average above EUR 70 million over two financial years. |
| D08 | 3 omits the maximum of 5 PARFs (Publications Office pages 21–22). |
| I01 | “Not specified” appropriately declines to name a winner from the retrieved specifications. It does not establish that no award exists elsewhere. |
| D07 | EUR 12 million matches page 20, but the at-least condition and two-year average are omitted. |
| D10 | “Europe” is too broad and omits main/backup environments and quick failover. The relevant requirement is on EuroHPC technical page 36; retrieval missed it. |
| D12 | The answer describes T3 on page 29, while the question asks about T1 on page 23. T1 requires a qualifying project lasting at least two years, an English execution, a client active in at least two countries with over 500 staff, and at least 75 EU FTEs within the specified reference window. |
| X02 | The output discusses commitment letters instead of turnover, and the JSON is truncated. Page 17 requires above EUR 650,000 under either of two alternatives; BUDG page 21 requires above EUR 70 million over two years. Retrieval missed EuroHPC page 17. |

Following inspection, the answer guard rejects isolated words and amounts and
rejects malformed JSON for structured prompts. Currency matching also handles
nonbreaking spaces. These checks reduce the observed false acceptances. They
cannot establish semantic correctness, completeness, or correct attribution for
arbitrary prose. The stored outputs precede these guard changes.
