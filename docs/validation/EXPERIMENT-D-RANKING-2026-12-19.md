# Experimental D source ranking

## Diagnosis

The frozen three-procedure C+ run retrieved the gold physical page in 29 of 30 cases, while only 13 answers fully met the requested scope. Eleven abstained, four were wrong and two were partial. For example, `new-11` selected a general contractor description despite the location page being available. `new-16` selected a truncated definition. `new-29` lacked the gold page in the top five. These are different failure modes. A selector cannot recover a missing page.

## Prototype

`core/generation/experimental_ranked.py` introduces an isolated `generate_d(model, question, hits, c_plus, names=None)` and `ranked_candidates`. D uses the same first five retrieved pages and the already generated C+ result. It builds contiguous, attributed source windows, ranks them using inverse page-frequency term overlap, phrase matches and small question-shape signals, and asks the existing constrained selector to choose among up to three. It retains the original C+ candidate for single-source accepted answers. It preserves C+ on selector failure or abstention and skips comparisons and multi-source results. A selected span can be expanded with adjacent source qualifications. The prototype does not change retrieval, train a model or alter application defaults.

The heuristic may replace a correct C+ answer with a worse one. It needs paired evaluation of gains and regressions, along with citation and abstention checks. The ranking is not an entailment test.

## Research

- Robertson and Zaragoza, [The Probabilistic Relevance Framework](https://doi.org/10.1561/1500000019), describes lexical relevance weighting. D uses a simple page-frequency heuristic and does not implement BM25.
- Nogueira and Cho, [Passage Re-ranking with BERT](https://arxiv.org/abs/1901.04085), study ranking retrieved passages with a query-aware model.
- Sachan et al., [Improving Passage Retrieval with Zero-Shot Question Generation](https://arxiv.org/abs/2204.07496), study a different way to rescore passages with a language model. D does not implement their likelihood method.

These papers motivate the experiment. Their reported gains do not establish gains on tender documents.

## Tests and freeze

`python -m unittest tests.test_experimental_ranked tests.test_experimental_fallback -q` passed 11 CPU tests. D is frozen before the paired run. The local file SHA-256 for `experimental_ranked.py` is `055a9427377770948fc6e4f89a61f015c7550d7562241b11cd61f2500d1253c1`. Working-tree line endings may differ after checkout. The test suite covers source attribution, deterministic ranking, failure, abstention and preserved multi-source answers.

## Paired evaluation

The monitored run produced 110 outputs per variant using the same retrieved pages. D output SHA-256 was `f83b9704e5b3d04ae174a40935a60f667a38d81c58202809a1eb0f5796735444`. The outputs and source keys remain local. The manual source grade below uses the full reference key for a complete answer, with partial for a correct but incomplete answer, wrong for a non-answer or incorrect claim, and abstain for insufficient evidence. This conservative grade can penalize omissions beyond the precise question scope. It has no independent human approval.

| Set | Complete | Partial | Wrong | Abstain |
| --- | ---: | ---: | ---: | ---: |
| D, original 80 | 55 | 15 | 8 | 2 |
| D, fresh 30 | 17 | 7 | 4 | 2 |
| D, total | 72 | 22 | 12 | 4 |
| C+ baseline, total | 74 | 15 | 5 | 16 |

D reduced abstentions but increased wrong answers. For example, `blind-02` describes jurisdiction without naming the courts, `blind-04` gives the score formula without the tie-break, and `new-16` ends before naming the supplier types. `new-13` discusses neutralising a risk without stating how to show its financial impact. A retrieved page or citation alone does not prove the answer addresses the question. Keep C+ as the default candidate and do not promote D on this evidence. A separate scope-only grade may differ.
