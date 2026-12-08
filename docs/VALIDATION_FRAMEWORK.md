# Validation framework

Task: acceptance criteria, actual test commands/results, regression tests, documentation and known limits, human review if required, reviewed and merged PR. A passing CI is not sufficient. Record commit and evidence; never mark Done on an agent's own assertion.

Phase: independently execute the corresponding VAL-PHASE task, verify prerequisites and integration with real inputs where applicable, record PASS/FAIL/BLOCKED and corrective tasks. Phase status remains validation pending until human review. A failed or blocked check is not pass.

Final: VAL-FINAL checks every mandatory item in assignment traceability against actual implementation, results and human review, complete deliverables and a live demo. Only then may a human approve READY FOR SUBMISSION. Template: [validation report](validation/REPORT_TEMPLATE.md).
