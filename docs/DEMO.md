# Live demo guide

A 15-minute walkthrough, with five minutes for questions. Explain that TenderGrowth compares hypothetical facts with examined criteria. Draft requirements remain unknown until a source-linked review is recorded. The release seed has draft records; a separately reviewed local demo can show reviewed conditions. See [project status](PROJECT_STATUS.md).

## Presentation pages

Start on **Problem & value**, then use **Architecture** to explain which parts
use a model and which use fixed rules. Open **Live demo** for the interactive
steps below. Under **Results**, compare Chunking, Reranking, Advanced RAG,
Prompts, Fine-tuning and Answer quality, then inspect individual **Examples**.
Close with **Limitations**. Each comparison has a collapsed **Details** section
with its sources. These pages read saved evidence and do not run inference.

In the GPU demo, **Use the generative model directly** is selected by default
and bypasses the measured final verification path. Clear it to try verification
first. The CPU launcher uses scoped verification only. The Run 2 prompt scores
are historical. The current baseline prompt explicitly requests citations.

Open **Advanced search settings** for reranking and **Answer settings** for
the available generation options. In the CPU walkthrough, the turnover
question returned **Insufficient evidence**. A passage marked for review is
only a search result. The scenario table shows draft expressions separately
from the status used in the counts.

## Before the room

- Use the local Windows demo data. The launcher stops below 1 GiB available RAM and needs about 35 GiB free disk.
- From the repository root, run `scripts/start_demo.ps1` in PowerShell. Open `http://127.0.0.1:8501` (or Streamlit's printed port). Load the model by asking the first sample question before presenting; that took about 11 seconds on the recorded machine.
- Stop with Ctrl+C in the launcher terminal. State is `%LOCALAPPDATA%\TenderAI-live-demo-state`; the seed is copied only when that folder is absent. Rename/remove it only after stopping the app to reset the demo.
- Backup: `scripts/start_demo.ps1 -Cpu`. It forces CPU and scoped-only output; expect slower operation and no generated short answer.
- Use `START_DEMO.bat` for the presentation, with Notices and Requirement extraction under Tools. `START_DEMO_TOOLS.bat` also displays Source search, Review, Company and scenario, and Upload document for technical questions. Both use the same demo state and accept `-Cpu` and `-Port 8502`.
- The tools launcher also shows technical Details sections. The standard launcher keeps the main controls and cited source passages visible.
- The launcher disables model downloads (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`), not TED requests. The live TED search can use the internet.

## Walkthrough

| Time | What to do and say |
|---|---|
| 0:00-1:30 | **Live demo** → **1. Company**. Under **Select or create a profile**, choose **New company**. Enter `Demo SME`; select **Synthetic company (not real company data)**. Set **Average annual turnover (last 2 years)** to `500000`, **Latest-year turnover** to `600000`, and **Currency** to `EUR`; click **Save profile**. These are synthetic facts. |
| 1:30-3:00 | **2. Notice**. Search `EUROHPC/2026/OP/0004` and select it. On **3. Requirements**, inspect the requirements, source pages and review status. The release seed contains drafts; inspect the status of each record in your local demo. |
| 3:00-4:30 | **4. Scenario**. Name it `Turnover increase`, change latest-year turnover to `700000`, save/select it, and click **Compare scenarios**. The turnover calculation changes. Only source-linked, reviewed conditions contribute to the reviewed counts; draft-derived calculations remain exploratory. |
| 4:30-5:30 | **Optional Source search (tools launcher)**. On **Source search**, ask `What is the minimum annual turnover required?`. Turn **Criterion and page focus** off and **Reranking** off, so the recorded pages below apply. Compare **Fixed** and **Section**, each with **Hybrid search** on and off. With the focus option on, all four configurations return the same top five, so leave it off. With focus off, the recorded top-five pages are: Fixed + hybrid `17, 38, 21, 30, 42`; Fixed without hybrid `38, 17, 21, 38, 39`; Section + hybrid `17, 38, 21, 42, 4`; Section without hybrid `17, 38, 21, 23, 13`. |
| 5:30-8:00 | **5. Question**. Set **Chunking strategy** to **Fixed**, turn **Hybrid search** on, turn **Parent page context** on, and turn **Criterion and page focus** on. Leave **Reranking** on (its default). Enter `What is the minimum annual turnover required?` and click **Search sources**; inspect the cited passage. Turn **Generate an answer from these sources** on, then turn **Generate short answer** on and click **Generate answer**. If the checks pass, say, "The short answer passed its source checks; here is the cited passage to inspect." If it is withheld, say, "The source check did not pass, so the app withholds a generated answer and shows the evidence for inspection." Page 17 says average of the last two years above EUR 650,000 OR latest year above EUR 650,000. The short-answer check covers numbers, currency, alternatives, periods and names. If discussing EUSPA, the source wording is "a minimum yearly turnover of EUR 8,750,000 in the last three years". An answer marked "broader search" is a longer quotation from a wider search, so check the cited page before saying it is right. |
| 8:00-9:00 | Replace the question with `Which company won the EUROHPC/2026/OP/0004 contract?`, search and generate. The expected response is abstention: the available source does not establish a winner. |
| 9:00-10:00 | **Optional retrieval comparison (tools launcher)**. Reranking is on by default, so the table already shows the fused order. For the comparison, untick **Reranking**, search again, then tick it and search again. EUROHPC page 17 stays first in both: with reranking off the pages are 17, 16, 12, 23, 49; with fused reranking they are 17, 16, 31, 20, 13. Explain that the reranker's rank is fused with the search rank, and that the table's score is the fused score. |
| 10:00-11:00 | In the prompt control, compare **Advanced (citations and uncertainty)** with **Baseline**. The comparison shows the baseline model gave a correct value, but the source check withheld its answer. This demonstrates that a plausible value alone is not enough to display it. |
| 11:00-12:00 | Open **Notices**. The live request starts on this page when you click **Search TED**; to persist returned notices click **Save these notices to the database**. The launcher permits the network request, so report success or connection failure accurately. |
| 12:00-15:00 | Open **Requirement extraction**. From **Example (real specification excerpts)** choose the EC_OP_2024_OP_0024 excerpt on page 20 about average yearly turnover of at least EUR 12,000,000 during the past two financial years. Check `ec_f1` under **Details · excerpt source**. Under **Model settings**, turn on **Compare with base model** and **Two-stage + schema (F, experimental)**. The recorded tuned result is `turnover_average >= 12,000,000 EUR`, with a 2-year window. The base result is `turnover_latest_year >= 12,000,000`, without currency or window. |

In step 4, select a saved scenario under **Scenarios to compare** to load its name, investment cost and changed company fields. When several scenarios are selected, the form shows the last selected scenario. The comparison uses all selected saved scenarios.

The standard demo launcher displays the extraction comparison and source warnings. Use `START_DEMO_TOOLS.bat` to also enter company facts for provisional assessment.

### Graded topics

| Topic | Demo moment |
|---|---|
| Data sources | **2. Notice**, source/page; **Notices**, live TED search |
| Chunking, embedding and retrieval | **Source search**, fixed/section chunks, hybrid toggle and recorded top-five pages |
| Retrieval and reranking | **5. Question**, English question, citations and rerank table |
| Prompt engineering | **5. Question**, prompt choice and withheld baseline answer |
| Fine-tuning | **Requirement extraction (fine-tuned)**, `ec_f1` paired extraction and limitations |
| Evaluation | Compare the Run 2 retrieval table and paired fine-tuning table in the report; describe metrics and the reused, non-independent excerpts |
| Interface | Guided **Flow** and the separate **Notices** and extraction pages |

## Likely professor questions

- How was fine-tuning measured? The same 22 inspected development excerpts and settings were used for the base model and V5 adapter: Core F1 rose from 19.35% to 59.09%, exact match from 0% to 27.27%, and schema validity from 27.27% to 77.27%. The later two-stage schema-constrained F inference method reached 71.11% Core F1, so that additional gain comes from inference, not fine-tuning alone. These excerpts were inspected during development and are not an independent test. See [paired comparison](validation/FINE-TUNING-PAIRED-2026-12-19.md) and [V5 F-H experiments](validation/V5-FGH-EXPERIMENTS.md).
- Why is reranking on by default? On the 19 development questions with the app's settings, the reranker alone ranked the first correct page lower (MRR@5 0.855 without it, 0.741 alone). Fused with the search rank it helped 2 questions, lost 1 and left top-three recall unchanged (0.947). It is kept as a second check, not as proof of better ranking. These questions were used while improving the search. See [app-settings retrieval results](../results/retrieval/app_settings.json) and the [Run 2 retrieval results](../results/run2/README.md), which were recorded on 13 December with earlier search code.
- Why quotations and a checked short answer? The interface shows source passages/pages and displays a generated short answer only after its checks for numbers, currency, alternatives, periods and names pass. The check supports inspection but does not prove full semantic correctness. See [answer panel](../app/answer_panel.py) and [grounded answer flow](../app/flow_page.py).
- What is unfinished? Human approval of requirements remains unfinished. Draft-derived comparisons are exploratory; unknown evidence cannot establish eligibility. See [workflow](../app/flow_page.py) and [project status](PROJECT_STATUS.md).
- Did you test on unseen tenders? Yes, once: on 23 December 2026 we tested ten EU tender documents the project had not used, with 36 questions and 36 clauses. On the first run the app fully answered 16 of 29 answerable questions correctly, gave one wrong answer and invented none; a later fallback search raised the same questions to 19 of 29, but that second number is not independent. An AI assistant wrote and graded the test and the team then checked it without changing a grade. It is a small first check, not an accuracy claim; see [held-out test](../results/heldout/README.md).

Do not claim complete eligibility, a probability of winning, or a verified result from draft requirements. Do not present results on 22 previously inspected excerpts as independent accuracy evidence. If the adapter/model fails, skip extraction and discuss the saved evaluation evidence honestly.
