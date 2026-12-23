# Optional QA window fallback

The previous C run abstained on eight of the 30 final questions. Inspection found the expected page absent from the retrieved five for one question. The other seven had relevant source windows but the existing passage selection or strict quotation path rejected them.

The isolated C+ experiment retains accepted C results. On abstention it ranks bounded source sentences, numbered clauses, footnotes and table rows, then asks the existing selector to choose a source window or abstain. Returned quotations retain document and page references. Lexical matching and model selection can still choose an irrelevant passage.

The source-window module SHA-256 is `402e97e6f0dfa518db34c891ca92158ef97afae56f55bf1c6b1b4a2183fd85ff`. The focused CPU command `python -m unittest tests.test_experimental_fallback tests.test_experimental_grounded -q` passed 13 tests. Candidate inspection found relevant windows for seven of the eight previous abstentions. This is development-set inspection and does not establish a model accuracy gain.

The final 30 questions informed the design. A later independent evaluation is required to measure generalization.

## Development regression

The frozen 80-question C+ output SHA-256 was `86ef3360774b44399b5d9d9f8b33bba6d052225e068bfe11c3cc71a07160a1e1`. Strict source grading produced the following counts.

| Method | Complete | Partial | Wrong | Abstained |
| --- | ---: | ---: | ---: | ---: |
| C | 55 | 10 | 1 | 14 |
| C+ | 63 | 11 | 1 | 5 |

The 66 previously accepted responses were preserved. Eight abstentions became complete and one became partial. The partial quotation was truncated before the second requested file format. No new wrong answers were observed in this run. The questions used to develop the fallback are included, so these counts are development regression evidence.
