# TenderAI: a grounded assistant for public tender requirements

Generative AI, final project. December 2026.

Team: [names and student numbers]

Repository: https://github.com/wekruh/TenderAI

## Abstract

TenderAI helps a bidder check one public tender's PDFs. It answers questions with cited pages, turns clauses into structured conditions, and compares them with company facts by fixed rules. On 19 retrieval questions used during development, the search in the app reached recall@3 0.947 and MRR@5 0.842, against 0.632 and 0.605 for dense search with fixed chunks. On 100 questions about notices, the final pipeline gave 76 fully correct answers and 3 wrong ones (provisional grades), against 59 and 7 for the first version. On 22 development excerpts, fine-tuning raised core condition F1 from 19.4 to 59.1, and an evidence step with an enforced format raised it to 71.1. On ten tender documents not used before, the app answered 16 of 29 answerable questions fully correctly, gave one wrong answer and invented none; core F1 was 81.2 for the fine-tuned model against 15.8 for the base model. The samples are small and the grades are not human-approved.

## 1. Problem and value

A bidder must find every requirement in a tender, check which ones the company meets, and cite where each one comes from. Tender requirements are clauses with thresholds, alternatives and scope. One clause in our data reads: "The Tenderer must have ISO 27001 certification or equivalent or be ISO 27001 compliant". A keyword search returns pages but not the condition. A database can store the clause, but it cannot interpret it.

TenderAI adds four things. Answers cite a document and page, and a citation must name a page that was retrieved. An extraction step turns a clause into a structured condition with a field, an operator, a value and a mandatory flag. A fixed-rule engine compares the condition with the company's facts, so the language model suggests and the rules decide. TenderAI does not predict the winner and does not decide eligibility.

## 2. System

![Figure 1. Architecture in three lanes, as in the app: answering a question, extracting a requirement, and comparing company facts. Blue boxes use the language or embedding models.](docs/figures/fig1_architecture.svg)

The three required data sources are:

- **PDF documents.** The local store holds 9 documents with 721 pages and 5,366 chunks. The retrieval experiment indexed 2,636 fixed-size and 2,730 section chunks from the same pages.
- **SQLite database.** Tables for procedures, notices, lots, documents, requirements, companies and scenarios. Company profiles and scenarios are stored here too.
- **TED API.** TED is the EU public procurement notice service. The Notices page searches by CPV (Common Procurement Vocabulary) code and date range, shows the notices with their source links, and saves them to SQLite. A test search for CPV 72000000 in November 2026 returned 5 of 4,977 matching notices. The repository also includes a saved snapshot of 300 TED notices.

Chroma, a local vector store, keeps the embeddings. An embedding model turns text into vectors, so that similar texts get close vectors. **all-MiniLM-L6-v2** is a small, English-centred embedding model from the Sentence-BERT family [5] that runs quickly on a CPU. **ms-marco-MiniLM-L-6-v2** is a cross-encoder: it reads a question and a passage together and scores the pair. It is slower, so the app lets the user switch it off. We chose **Qwen2.5-3B-Instruct** [6] for generation and for the fine-tuned model; it uses 4-bit loading on an 8 GB GPU. Our first fine-tuning run used Qwen2.5-1.5B-Instruct on a Kaggle T4; its results are kept for reference.

## 3. Retrieval, chunking and advanced RAG

Our pipeline follows retrieval-augmented generation (RAG) [1]: passages are retrieved first, and the language model answers from them.

<!-- h2: 3.1 Chunking and Search -->

We compare two chunking strategies. **Fixed chunks** are 900 characters with 150 characters of overlap, so text cut at one edge appears in the next chunk. **Section chunks** group paragraphs within one page up to 900 characters; a longer paragraph is cut with no overlap. On top of dense search (search by embedding similarity), we use three advanced techniques:

- **Hybrid search** adds BM25 keyword scores (a classic term-matching score) to the vector scores by reciprocal rank fusion [2]. Clauses contain exact codes, amounts and certificate names such as "ISO 27001", and keyword scores match them well.
- **Parent pages** give the model the full PDF page, up to 3,500 characters, around each matched chunk. A condition, its period and its exceptions often sit on different lines of one page.
- **Criterion focus** ranks each page by short, overlapping windows of text, so one clause is not diluted by a long page. A criterion code such as "T5" in the question gets priority.

The **procedure filter** limits search to the procedure named in the question.

<!-- h2: 3.2 Evaluation Measures -->

Our evaluation set has 30 test cases: 10 easy, 13 medium and 7 hard. Nine are structured questions about TED notices, and four are multi-source questions that combine a PDF with company facts (Section 4). An AI assistant drafted the cases, and a human reviewer checked each one against the source pages. Nineteen cases have known pages for retrieval; 20 were used for the prompt test. The 100 notice questions in Section 4 are a separate set with provisional grades only.

For the 19 retrieval questions, **Recall@k** is the share of a question's known correct pages found in the top k results, averaged over questions. **MRR@5** (mean reciprocal rank) gives each question 1 divided by the rank of its first correct page within the top five, or 0 if none is there. The search was improved with the help of these same 19 questions, so the numbers are optimistic for new tenders.

<!-- h2: 3.3 Results -->

Table 1. Retrieval on 19 questions, searching only the procedure named in each question. Higher recall and MRR are better; lower seconds are better.

<!-- widths: 0.36,0.16,0.16,0.16,0.16 -->
| Configuration | Recall@3 | Recall@5 | MRR@5 | Median seconds |
|---|---:|---:|---:|---:|
| Dense, fixed chunks | 0.632 | 0.737 | 0.605 | 0.030 |
| Dense, section chunks | 0.632 | 0.711 | 0.563 | 0.027 |
| Hybrid, fixed chunks | 0.789 | 0.816 | 0.781 | 0.044 |
| + parent page | 0.789 | 0.816 | 0.781 | 0.043 |
| + criterion focus | 0.947 | 1.000 | 0.855 | 0.089 |
| + reranker alone | 0.868 | 0.921 | 0.741 | 0.651 |
| + reranker fused (used in the app) | 0.947 | 0.947 | 0.842 | 0.644 |

Fixed chunks beat section chunks on recall@5 and MRR@5, so we chose fixed chunks. Hybrid search raises both measures and gives the largest MRR@5 gain. Parent pages change no score, because they change only the text the model reads; their value must be measured in the answers. Criterion focus gives the largest recall@5 gain. With 19 questions, small differences are not proof of a better method.

![Figure 2. Recall@5 and MRR@5 for the seven configurations in Table 1. Zero-based axes.](docs/figures/fig2_retrieval.svg)

<!-- h2: 3.4 Reranking -->

The cross-encoder scores the 30 best candidates from the search. In the app, its rank is fused with the search rank: each candidate gets 1/(60 + search rank) plus 1/(60 + reranker rank), and the list is sorted by that sum (reciprocal rank fusion [2]). This limits how far one low reranker rank can push a page down, but it does not prevent it, as question D10 shows below.

Reranking alone ranked worse: MRR@5 fell from 0.855 to 0.741. The fused version improved 2 questions, worsened 1 and left 16 unchanged. Recall@3 stayed at 0.947, recall@5 fell from 1.000 to 0.947, and MRR@5 fell from 0.855 to 0.842. Table 2 shows D05, which improved, and D10, which dropped out.

Table 2. Two questions from the reranking test. Page numbers are within the named document.

<!-- widths: 0.42,0.12,0.15,0.14,0.17 -->
| Question (case) | Correct page | Rank without reranker | Rank with fused reranker | Top five with fused reranker |
|---|---|---:|---:|---|
| Project references, EUSPA/OP/04/25 (D05) | page 41 | 2 | 1 | 41, 51, 39, 49, 25 |
| Peer-review platform hosting, EUROHPC/2026/OP/0004 (D10) | page 36 | 1 | not in top five | 10, 5, 74, 6, 43 |

We also tried the larger BAAI/bge-reranker-base. Its fused MRR@5 was 0.785, at about 3 seconds per query on the CPU against 0.65 seconds, so we did not use it. Reranking is an active step of the app, but on this small set it did not raise the average. A likely reason, which is our assumption, is that the model was trained on general web search questions, not on tender clauses.

## 4. Prompts and answer quality

We compared two prompts. The **baseline prompt** (prompts/baseline.txt) asks for an answer from the provided evidence, with document and page cited, and says when evidence is insufficient. The **advanced prompt** (prompts/advanced.txt) treats document content as untrusted evidence, answers exactly 'Insufficient evidence' when the sources do not state the fact, does not infer award winners, eligibility or chances of winning, and returns JSON with keys answer, citations and uncertainty. The app uses it by default.

We ran both prompts on 20 generation questions, with reranked search and with the procedure filter, on 12 December 2026, with the earlier search version (no criterion focus). "Correct page cited" needs the known correct page among the citations. "Point coverage" is a word-overlap heuristic, not a human judgement. Table 3 reports the results.

Table 3. Two prompts on 20 questions, for two searches.

<!-- widths: 0.34,0.165,0.165,0.165,0.165 -->
| Search and prompt | Point coverage | Correct page cited | Unsupported citation | Valid JSON |
|---|---:|---:|---:|---:|
| Reranked, no filter, baseline | 0.395 | 0.105 | 0.200 | 0.000 |
| Reranked, no filter, advanced | 0.153 | 0.368 | 0.050 | 0.850 |
| Procedure filter, baseline | 0.368 | 0.053 | 0.200 | 0.000 |
| Procedure filter, advanced | 0.206 | 0.474 | 0.000 | 0.900 |

The advanced prompt cites better: it names the correct page in 47% of answers against 5% for the baseline, and it returns valid JSON in 90%. With the procedure filter it had no unsupported citation. But it covers fewer expected points (0.206 against 0.368). We keep it because the app needs JSON that it can check and citations that it can trace; the lower coverage is a weakness.

**Multi-source questions.** Four test cases combine the PDF with company facts. M01 asks whether a synthetic company with EUR 700,000 turnover in the latest year and a two-year average of EUR 600,000 meets the EUROHPC/2026/OP/0004 turnover criterion. With the procedure filter and the advanced prompt, the model's yes or no agreed with the reference in three of four cases (M01, M02, M03). In M04, the company profile had no turnover figures, and the model answered "Yes" where the reference is "Unknown". This is why fixed rules, not the model, compare company facts: a missing value gives Unknown. In the app, a TED notice selects the procedure, the PDF gives the requirement, and SQLite holds the company facts and requirement records; only human-verified records count as reviewed.

To measure answer quality end to end, we graded 100 questions about notices across the pipeline versions as fully correct, partly correct, wrong or not answered. A correct abstention counts as not answered. Figure 3 shows the grades.

![Figure 3. Grades for 100 notice questions for each pipeline version (provisional).](docs/figures/fig3_answer_quality.svg)

- **Document knowledge base:** a local index of clauses, dates, amounts and table rows.
- **Labelled-field rules:** answers come from labelled fields only when the label is unique.
- **Field evidence selection:** a field is read only within one document, procedure, lot and version.
- **Retry for unanswered:** a second search, limited to the known document.
- **PDF index and intent routing:** pages keep their physical page numbers; a small local model routes each question.
- **Evidence verification:** new evidence must match the exact text of the cited page; some earlier answers are kept without this check.

By verification path we mean this last version. Matching the text on the page does not prove that the answer is right, so a person must still read the source. Of the 100 questions, 90 are answerable and 10 are not. Of the 16 unanswered questions in the final version, nine are correct refusals; the other seven are answerable questions.

Fully correct answers rose from 59 to 76, and wrong answers fell from 7 to 3. Compared with the version before it, the final version has one fewer fully correct answer (76 against 77) and one more partly correct (5 against 4). We chose it because it did better on 40 questions about later notices, with 30 fully correct answers against 26, and stayed at 9 of 16 on two long tender documents. We had already seen these later questions when we scored it. The live app answers directly by default, so the 76 figure belongs to the verification path, not to the default answer.

## 5. Fine-tuning

**Task.** The task is to turn a requirement clause into a structured condition with the fields shown below.

**Base model and data.** The base model is Qwen2.5-3B-Instruct. The training data is synthetic: a script writes requirement clauses from templates with their correct structured output, and we extended it with harder cases. Templates are never shared between training and validation, so validation measures unseen wording. The set has 2,010 training and 46 validation examples. The 22 real excerpts used for evaluation were not used for training, but we looked at them during development. A synthetic pair, shortened to the key fields, has the input "(a) Data Engineer: German at level C1 or higher of the Common European Framework of Reference." and the output `{"type": "staff_language", "mandatory": "mandatory", "expression": {"op": "ge", "field": "language_level", "value": "C1", "language": "German"}}`

**Method.** QLoRA [4] loads the base model in 4-bit NF4 format with double quantization and trains only small LoRA adapter matrices [3] on top, so training fits in 8 GB. Settings: LoRA rank 16, alpha 32, dropout 0.05, learning rate 1e-4 with a cosine schedule, batch size 1 with 8 gradient accumulation steps, and 2 epochs (502 optimizer steps). Training took 4,554.7 seconds (about 76 minutes) on an RTX 4060 with 8 GB. The checkpoint with the lowest validation loss, step 400, was selected.

![Figure 4. Left: core condition F1 on the same 22 development excerpts (zero-based). Right: training and validation loss on a log scale; the red square marks the selected checkpoint.](docs/figures/fig4_finetuning.svg)

Table 4. Results on the same 22 development excerpts, scored the same way.

<!-- widths: 0.26,0.18,0.18,0.18,0.20 -->
| Metric (%) | Base model | Fine-tuned model | + evidence step | + evidence step and enforced format |
|---|---:|---:|---:|---:|
| Core F1 | 19.35 | 59.09 | 69.77 | 71.11 |
| Core precision | 14.63 | 56.52 | 68.18 | 66.67 |
| Core recall | 28.57 | 61.90 | 71.43 | 76.19 |
| Exact match | 0.00 | 27.27 | 31.82 | 31.82 |
| Schema validity | 27.27 | 77.27 | 81.82 | 100.00 |
| Field F1 | 32.26 | 72.73 | 79.07 | 80.00 |

Core F1 combines precision and recall over the core conditions. Schema validity is the share of outputs that match the JSON schema. The "+ evidence step" first finds verbatim evidence spans, then extracts conditions from them. The last column also enforces the output format; it is the version used in our demo.

Fine-tuning raised core F1 by 39.7 points, from 19.35 for the base model to 59.09. The extraction method adds 12.0 points more: 10.7 from the evidence step and 1.3 from the enforced format. Precision is higher with the evidence step (68.18) than with the enforced format (66.67). We also tried other variants. An earlier, smaller 1.5B model reached a core F1 of 28.6 with six examples in the prompt and 54.5 after fine-tuning. For the 3B model, an instruction to use only supported facts lowered the two-step result to 53.3, so we left it out.

## 6. Test on unused tenders

The earlier sets were used during development. On 23 December 2026 we therefore ran a separate test on ten EU tender documents that the project had not used. The set has 36 questions, 29 with an answer in the document and 7 without, and 36 clauses for extraction. An AI assistant wrote the questions, the reference answers and the grades, and no human has reviewed them. Questions, references and scoring rules were fixed before the model ran.

Table 5. Question answering on 36 questions about unused tenders. The first column is the independent result. The second column repeats the same questions after a fix that was designed from their errors, so it is not independent.

<!-- widths: 0.46,0.27,0.27 -->
| Outcome | First run | After the fix, same questions |
|---|---:|---:|
| Fully correct (of 29 answerable) | 16 (55%) | 19 (66%) |
| Partly correct | 3 | 3 |
| Wrong | 1 | 1 |
| No answer although the document has one | 9 | 6 |
| Invented answer (of 7 without an answer) | 0 | 0 |

The search found the correct page in the top five for all 29 answerable questions, so the main weakness was too many refusals. In six of the nine refusals, a word-overlap filter removed the right sentence before the model saw it, for example when the question said "how long" and the document said "duration". In the other three, the model saw the right passage and did not choose it.

The fix adds a second look only when the first pass finds no answer: the model judges whole sentences from the retrieved pages one by one, and the app shows the accepted passage as a quotation to review. It answered three more questions. The 34 answers already given on these and the 19 retrieval questions did not change, and 20 extra questions on topics absent from the documents were all refused. The effect on other new tenders is not measured.

On the 36 clauses, with the same extraction method, core F1 was 15.8 for the base model and 81.2 for the fine-tuned model. The two-step version with an enforced format reached 77.1, so it did not repeat its small lead from Table 4. Neither fine-tuned version extracted the weight from any of the six award-weight clauses. With 29 questions the uncertainty is large: a 95% interval for the first result is about 38% to 72%.

## 7. Application

![Figure 5. Live answer in the app with its cited page (base model, adapter disabled).](docs/figures/fig5_live_answer.png)

The answer in Figure 5 gives both alternatives in the clause. It cites EuroHPC_admin, page 17, and the app states that the model answer is not automatically verified.

In Figure 6, the excerpt asks for an average yearly turnover of at least EUR 12 000 000 over two financial years. The base model gives the latest year without a currency. The fine-tuned model gives the two-year average in euros.

Table 6 lists successful and failed cases. A valid format or a found page does not make an answer right, so the app always shows the source.

Table 6. Five recorded cases, two successful and three failed. They are single cases, not accuracy estimates.

| Outcome | Question or clause | System output | Why |
|---|---|---|---|
| Correct | What is the minimum yearly turnover and which years apply? | The Tenderer must have a minimum yearly turnover of EUR 350,000.00 in the last three years preceding the year of launch. | It found both the amount and the period. |
| Fixed by tuning | the average yearly turnover during the past two financial years of at least EUR 12 000 000 | Base: latest year, at least 12,000,000. Fine-tuned: average over 2 years, at least EUR 12,000,000. | The base model chose the wrong period and omitted the currency. |
| Missing option | The Tenderer must have ISO 27001 certification or equivalent or be ISO 27001 compliant | ISO 27001 certification or equivalent. | The earlier 1.5B model dropped "or be ISO 27001 compliant". |
| Unsupported | Who was awarded the generator sets maintenance contract? | The Belfast Health and Social Care Trust was awarded the generator sets maintenance contract. | The notice lists the trust but does not say it won. |
| Wrong refusal | How does the minimum yearly turnover differ between lots? | Insufficient evidence | The search found the page with both thresholds. |

![Figure 6. Requirement extraction in the app: the excerpt and the base-model and fine-tuned results side by side. The company value is left blank, so the rule result is Unknown.](docs/figures/fig6_requirement_extraction.png)

## 8. Limitations, responsible use and resources

**Limitations.** The retrieval set has 19 questions, and the search was tuned on them. The 100 notice questions informed development, and ten of them ask for information the notices do not contain. All grades are provisional and not human-approved. The fine-tuning comparison uses 22 development excerpts, and the training data is synthetic. The test on unused tenders is small, covers only English documents of EU bodies, and was written and graded by an AI assistant. The documents and questions are in English. The fixed rules check conditions against company facts entered by the user; they are not legal advice and do not establish eligibility or predict a result.

**Privacy and security.** The demo uses public tender documents and synthetic company data. Models run locally, so no company data is sent to a cloud model. Document text is treated as untrusted evidence in the prompt. Answers show their sources, and the user must read the cited page.

**Resource use.** Fine-tuning ran on one RTX 4060 with 8 GB for about 76 minutes. The CPU backup mode is slower and does not generate a short answer. Retrieval took 0.03 to 0.65 seconds per query (Table 1).

**Use of AI tools.** Coding assistants (Claude and Codex) helped write code, tests and this report, and proposed the provisional answer grades. AI assistants also wrote the questions and reference answers for the test on unused tenders and graded its answers; no human has reviewed them. The team is responsible for every result and statement in this report.

**Conclusion.** Hybrid search, parent pages and criterion focus found more correct pages than dense search: recall@3 rose from 0.632 to 0.947. Fine-tuning, followed by an evidence step and an enforced format, raised core F1 from 19.4 to 71.1 on our development excerpts. On unused tenders the app rarely gave wrong answers but refused too often. The next step is a larger independent test set, graded by a human reviewer.

**Reproduce.** The code, instructions and result files are in the repository; start with README.md. For the offline demo, run `scripts/start_demo.ps1` (see docs/DEMO.md and README.md).

## References

[1] Lewis et al. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. arXiv:2005.11401.

[2] Cormack et al. (2009). Reciprocal rank fusion outperforms Condorcet and individual rank learning methods. SIGIR 2009, doi:10.1145/1571941.1572114.

[3] Hu et al. (2021). LoRA: Low-Rank Adaptation of Large Language Models. arXiv:2106.09685.

[4] Dettmers et al. (2023). QLoRA: Efficient Finetuning of Quantized LLMs. arXiv:2305.14314.

[5] Reimers and Gurevych (2019). Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks. arXiv:1908.10084.

[6] Qwen Team (2024). Qwen2.5 Technical Report. arXiv:2412.15115.
