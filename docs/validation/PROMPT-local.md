# Local prompt comparison and source context

On 2026-12-16, `python scripts/compare_prompt_smoke.py` retrieved the same
five EuroHPC pages for both prompts and used the same base Qwen model,
greedy decoding and a 180-token limit. The question was “What is the minimum
annual turnover required?”

| Prompt | Answer | Citations | Support check |
|---|---|---|---|
| Default advanced | EUR 650,000 | EuroHPC_admin 17, 20 | Passed |
| Experimental advanced_v2 | EUR 650,000 | EuroHPC_admin 20 | Failed |

Both outputs were valid JSON. Neither explained the alternative turnover
periods. The experimental prompt remains opt-in through the model API and
is not the application default. One example cannot establish a quality gain.
The historical Kaggle results used the original advanced prompt.

The application now displays a short source window around a numeric answer
when the number occurs on a cited, retrieved page. The EuroHPC page 17 window
contains both the two-year average and latest-year alternatives. This helps
readers inspect the context. It does not validate the answer or guarantee
that every alternative was found. Unsupported answers remain hidden.

A focused unit test checks source-window selection, citation scope and
preservation of a nearby alternative. A real local page was also checked
directly. Broader semantic evaluation and human review remain pending.

After the source-window change, a second real Streamlit browser run displayed
the EuroHPC source context beside the numeric answer. The displayed window
included the alternative periods. The underlying model answer remained brief.
