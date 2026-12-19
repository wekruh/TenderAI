# QA structure follow-up

The fresh-question rehearsal exposed missed passages despite the reference pages appearing in the retrieved top five. Candidate construction was sensitive to PDF headings, lists and table rows, and a score question selected a financial formula. The partial answer ended at a page boundary.

The selector now offers bounded source windows for explicit headings, list alternatives and table rows when the existing selection has no suitable candidate. It keeps the existing candidates where possible. Additional guards reject incomplete quotations, mismatched score types, missing requested labels and incomplete sets of named templates. The model still selects a source passage or abstains.

Focused CPU tests passed with `python -m unittest tests.test_contextual_passages tests.test_structured_answer_passages tests.test_answer_context_expansion tests.test_source_selection_diagnostics tests.test_generation tests.test_demo_qa_sources -q` (46 tests). The new behavior requires inference regression verification. Candidate recovery alone does not establish answer correctness.

The fresh set informed this change and is now a development regression set. A separate blind evaluation is needed for a new generalization claim.
