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
