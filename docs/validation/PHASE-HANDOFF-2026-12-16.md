# Phase validation handoff

This is a preparation inventory for independent validation. No phase is
approved here. Each phase needs a separate `VAL-PHASE-*` report and human
review under [the validation framework](../VALIDATION_FRAMEWORK.md).

| Phase | Evidence available | Independent checks still needed |
|---|---|---|
| 00 | Feasibility reports, real TED query, local model and adapter smoke | Recheck feasibility risks and qualified originality |
| 01 | README, CI setup, 125 local tests, task validator | Clean install on target platforms and privacy checks |
| 02 | Source manifest, strict evaluation validation, reviewed labels | Verify all document/procedure/lot/version mappings and split provenance |
| 03 | Decision and growth tests, EuroHPC walkthrough | Inspect source evidence and real-source regression cases |
| 04 | Run 2 retrieval and prompt experiments, local source-context check | Review citation entailment and insufficient-evidence behavior |
| 05 | Run 2 training log and held-out metrics, local PEFT smoke | Review artifact provenance and platform coverage |
| 06 | Real Streamlit walkthrough and post-change source-context check | Human usability review and additional procedures |
| 07 | 30 reviewed cases, run 2 ablations, EVAL-004 evidence inventory | Independently score representative failures and end-to-end coverage |
| 08 | Six-page report draft, setup and demo guide | Review the final package and repeat clean installation |

The local database inspected on 16 December contained six documents and
20 requirement rows. Two documents had no procedure ID, and all six lacked
lot and version values. Fifteen requirements were machine-extracted and five
had partial manual review. These counts describe this local database only.
Unknown metadata must remain unknown. Verify mappings against the official
sources before relying on scoped comparisons.

Use [the report template](REPORT_TEMPLATE.md) to record actual commands,
revision, findings and corrective task IDs. `VAL-FINAL` remains blocked until
all mandatory evidence and human submission approval are in place.
