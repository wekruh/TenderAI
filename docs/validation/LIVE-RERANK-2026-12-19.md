# Live hybrid search and reranking check

An isolated copy of the local Streamlit database and index was opened in
headless Chrome. The run used the cached MiniLM embedding and MS MARCO
cross-encoder on CPU, with network model access disabled. The same English
question and procedure scope were submitted twice, first with hybrid search
and then with reranking enabled.

| Rank | Hybrid page | Reranked page | Cross-encoder score |
|---|---:|---:|---:|
| 1 | 51 | 41 | 4.1626 |
| 2 | 41 | 50 | 3.7068 |
| 3 | 39 | 39 | 3.1902 |
| 4 | 49 | 51 | -0.0961 |
| 5 | 52 | 31 | -0.9583 |

The document was EUSPA_OP_04_25. The question asked how many software
development project references a tenderer must provide and under which
conditions. Results and scores were rendered in the actual UI, with no
Streamlit exception. The cross-encoder moved page 41 to the first position.
This one scoped check verifies operation, not general retrieval accuracy.
The 19-question comparison in [CPU retrieval](CPU-RAG-RETRIEVAL.md)
showed lower MRR with reranking, so the default remains disabled.

The isolated run, server log and browser result text are stored under
`%LOCALAPPDATA%/TenderAI-live-rag-audit`. The browser was automated using
Playwright and the installed Chrome. The first run failed on a checkbox
locator, then passed after selecting its visible label. No user database,
model weights or application defaults were changed.
