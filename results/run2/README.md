# Kaggle run 2 — RAG + fine-tuning (2026-12-12)

Produced by `scripts/kaggle_run2.ipynb` on Kaggle (Tesla T4). In one run it:

1. downloaded and hash-checked all 9 PDFs;
2. built the database and both chunk indexes over every document (2 636 fixed / 2 730 section chunks);
3. checked every evaluation quote against its PDF page (`validate_eval.txt`: 30 cases, 22 quotes, all found);
4. ran the RAG experiments with the procedure scope filter;
5. ran the leakage check, base model, 6-shot baseline, QLoRA v2 training and the fine-tuned model.

Not committed:
- the adapter weights (`adapter_finetuned_v2/`, 74 MB `.safetensors`), which stay in the Kaggle output;
- the PDFs.

**Review status.** On 2026-12-13, after this run, Mohammed Mustafa Kareem Kareem human-verified all 30 evaluation cases and all 22 real-excerpt labels (`data/reviews/2026-12-13_review.csv`, PR #59). No case or label changed, so the numbers below stand as computed. The sets are small, so read differences with care. Run 1 numbers (`results/rag`, `results/finetune`) are not comparable one-to-one:
- run 1 indexed 6 of the 9 documents and scored retrieval on 10 questions;
- run 2 indexes all 9 and scores 19 questions, so more pages compete for the top ranks.

## RAG retrieval (page level, n=19)

| Config | R@1 | R@3 | R@5 | MRR@5 | s/query |
|---|---:|---:|---:|---:|---:|
| Dense, fixed | 0.210 | 0.526 | 0.579 | 0.355 | 0.066 |
| Dense, section | 0.237 | 0.447 | 0.526 | 0.392 | 0.042 |
| Hybrid + parent page, fixed | 0.421 | 0.658 | 0.658 | 0.526 | 0.258 |
| … + scope filter | **0.474** | 0.658 | 0.684 | **0.581** | **0.074** |
| … + rerank | 0.342 | 0.553 | 0.605 | 0.461 | 0.682 |
| … + rerank + scope filter | 0.395 | 0.658 | **0.711** | 0.539 | 0.158 |
| … + rerank, section | 0.447 | 0.553 | 0.553 | 0.517 | 0.336 |

Findings:

1. **Hybrid search stays the main gain** over dense search: MRR@5 0.355 → 0.526.
2. **The scope filter helps and is cheaper.** When the question names a procedure, searching only that procedure's documents raises MRR@5 from 0.526 to 0.581 and cuts query time 3.5×.
   - Without the filter, the reranked list for D02 (EuroHPC turnover) puts EC OP/2024/OP/0024 p20 and Eurofound p30 first. The model then answered with the EC tender's EUR 12,000,000.
   - D09 rises from MRR 0.25 to 1.0 once BUDG pages are filtered out.
3. **The general cross-encoder still lowers ranking quality** without the filter (MRR@5 0.526 → 0.461). The run logged 855 cross-encoder scores, none NaN or infinite, so the run-1 result is not a macOS-only artefact. With the filter it gives the best R@5 (0.711) but a lower R@1.
4. D03, D06 and D10 are not in the top 5 for any configuration.

## RAG generation (n=20 per row)

Kaggle's own scoring (`summary.md`):

| Retrieval · prompt | Point coverage* | Cites gold page | Unsupported citation | Insufficient handled | JSON valid | Hidden by support check |
|---|---:|---:|---:|---:|---:|---:|
| rerank · baseline | 0.395 | 0.105 | 0.200 | 0.850 | 0.000 | 1.000 |
| rerank · advanced | 0.153 | 0.263 | 0.200 | 1.000 | 0.850 | 0.300 |
| scoped · baseline | 0.368 | 0.053 | 0.200 | 0.850 | 0.000 | 1.000 |
| scoped · advanced | 0.206 | **0.474** | 0.050 | 0.950 | 0.900 | 0.350 |

\* token-overlap heuristic.

- **Baseline answers are always hidden.** The baseline prompt asks for no citations, so the support check never has a page to compare the answer with.
- **The advanced prompt with scoped retrieval cites the gold page in 47% of answers.** It reaches 26% with the unscoped reranked list.

**Bug found while reading the answers** (fixed in PR #57, RAG-005): document names like `EC_OP_2024_OP_0024` lost their `P_0024` in name matching. Effects:
- a correct citation written as `EC_OP_2024_OP_0024_page_21` counted as invalid;
- the correct D08 answer ("3", quoting page 21) was hidden.

`scripts/rescore_rag_generation.py` with the fixed parser gives the following. The support-check column needs page text, so it cannot be recomputed offline.

| Retrieval · advanced | Cites gold page | Unsupported citation |
|---|---:|---:|
| rerank | 0.263 → 0.368 | 0.200 → 0.050 |
| scoped | 0.474 → 0.474 | 0.050 → 0.000 |

`generation_rescored.json` and the re-scored table in `summary.md` were refreshed after #57 was merged (`python3 scripts/rescore_rag_generation.py results/run2/rag`). The other tables in `summary.md` are Kaggle's own pre-fix scoring.

## Fine-tuning (Qwen2.5-1.5B-Instruct, QLoRA)

**Training.**
- Data: 1 029 synthetic training examples (`train_v2.jsonl`) and 94 validation examples.
- Schedule: 2 epochs, 130 steps, 25.2 min on the T4, 7.2 GB peak memory.
- Loss: train 0.033 overall, with 0.001 on the last steps. Validation loss reached its minimum 0.0407 at step 60 and ended at 0.0431, an early sign of overfitting.
- Validation was used only to report loss; no checkpoint was selected on it.

**Leakage.** `finetune.leakage` found 0 training/test pairs with a shared 8-word shingle. There are 7 warnings, all `euspa_t5` against validation, on the generic phrase "have ISO certification or equivalent".

### Real tender excerpts (n=22, human-verified labels)

| Metric | Base | 6-shot | Fine-tuned v2 |
|---|---:|---:|---:|
| Schema valid | 0.136 | 0.182 | **0.818** |
| Type accuracy | 0.364 | 0.409 | **0.682** |
| Scope accuracy | 0.091 | 0.545 | **0.818** |
| Mandatory accuracy | 0.818 | 0.773 | **0.955** |
| AND/OR structure | 0.591 | 0.500 | **0.682** |
| Core condition F1 | 0.000 | 0.286 | **0.545** |
| Condition F1 (with qualifiers) | 0.000 | 0.082 | **0.227** |
| Exact match | 0.000 | 0.000 | **0.182** |
| Seconds / example | 1.29 | 1.82 | 1.47 |

All three models produce valid JSON on every excerpt.

Errors read by hand (fine-tuned v2), which a reviewer should keep in mind:
- **Alternatives dropped.** `euspa_t5` keeps "ISO 27001 or equivalent" but drops "or be ISO 27001 compliant". That alternative decides the M02 demo case, so the decision engine must not rely on the model alone.
- **Invented content.**
  - `budg_ffc` (a foreign-subsidy notification duty) became a EUR 4,000,000 turnover rule.
  - `ec_patch` (apply updates within 30 days) became a security-clearance rule.
  - `hpc_p2` doubled the developer count.
- **Wrong field.** `ec_guarantee` (12-month guarantee) became `delivery_days`, not `warranty_months`.
- **Qualifiers off-schema.** It uses `role` where the label has `language` or `domain`, and writes `role` twice in one object (`hpc_team`).
- **Correct:**
  - thresholds and operators for staff experience and language levels;
  - turnover F1 (`ec_f1`) and `hpc_t1`, exact matches;
  - the AI-use clause (`budg_ai`), correctly given no condition.

### Synthetic test (n=148, tuned-on-test)

Fine-tuned v2 reaches exact match 0.750 and core F1 0.877. The 6-shot model reaches 0.074 and 0.275.

The v2 examples were written after reading run-1 test errors, so the synthetic numbers are optimistic. Report the real-excerpt table instead.
