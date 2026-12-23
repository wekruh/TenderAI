# Ten-question source check

The local rehearsal used ten English questions over five public procurement
procedures. The question and reference files are separate in
`%LOCALAPPDATA%/TenderAI-demo-qa`. References were prepared before the run and
were not sent to generation. Original PDF SHA-256 values and page bounds were
checked using `scripts/check_demo_qa_sources.py`. No private source files are
included in Git.

The application used scoped hybrid retrieval with reranking off and the local
NF4 model. Results are in the local
`%LOCALAPPDATA%/TenderAI-final-rehearsal/qa-results.json`.
This is a small, manually reviewed demonstration diagnostic, not an
independently adjudicated benchmark.

| Question | Source page | Top five contains page | Source comparison |
|---|---:|---|---|
| demo-02 | 32 | Yes | Complete for requested threshold and period. |
| demo-03 | 33 | Yes | Partial. Missing interim administrative services and five-year period. |
| demo-07 | 56 | Yes | Complete for requested threshold and period. |
| demo-08 | 56 | No | Wrong passage. Staff security experience replaces company guarding experience. |
| demo-13 | 39 | Yes | Abstained despite retrieved lot thresholds. |
| demo-15 | 40 | Yes | Complete for requested contract manager experience. |
| demo-20 | 50 | Yes | Abstained despite retrieved alternative legal evidence. |
| demo-23 | 50 | Yes | Abstained despite retrieved conditional statement requirement. |
| demo-25 | 38 | Yes | Complete for requested average turnover and closed years. PDF extraction splits a word. |
| demo-29 | 39 | Yes | Abstained despite retrieved activity counts, value and period. |

Nine source pages appeared in the top five. Six answers cited a page and four
abstained. Five answers cited the expected page. Of these, four answered the
requested details and one was incomplete. Citation validation alone did not
prevent the wrong-page answer.

The source pages were checked against the original documents. Some relevant
qualifiers occur outside the selected passage. These results do not establish
generalization or complete tender eligibility. The references have not received
independent human approval.

## Verification

Run `python scripts/check_demo_qa_sources.py --questions PATH --references PATH`
with the two local JSON files. The command checks identity, hashes and page
bounds. Run `python -m unittest tests.test_demo_qa_sources` for the focused
tests. Semantic assessment requires reviewing the cited source passages.
