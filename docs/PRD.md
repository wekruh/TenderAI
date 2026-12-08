# Product requirements

## Problem and users

Software SMEs need to understand public procurement requirements, preserve the evidence behind decisions, and compare capability investments against historical opportunities. The initial corpus prioritizes English-language European IT/software tenders. A procurement specialist reviews requirements; a company user maintains a profile and explores scenarios; a student evaluator verifies system behavior. The proposed historical investment comparison is a product hypothesis, not proof of market novelty.

## Target user journey

1. Enter a company profile, including evidence, dates and whether the profile is synthetic.
2. Discover TED notices and distinguish competition, award and amendments; select a procedure and, where known, a lot.
3. Inspect the linked specification and page-level excerpts; a human verifies candidate requirements and alternatives.
4. Compare applicable requirements with company facts. Show satisfied, not satisfied, unknown or not applicable, with evidence and date. Missing or partial evidence cannot establish full eligibility.
5. Create one or more hypothetical investments and compare resolved barriers, remaining failures and unknowns. Count the same historical opportunity once; show user-entered costs without claiming ROI, future eligibility or probability of winning.
6. Ask a question that can combine tender, company and scenario information; cite the correct source/page and explicitly report insufficient evidence.
7. Examine evaluation cases and experiment results.

## MVP acceptance and non-goals

The integrated app must meaningfully use a document corpus, structured database and external data API; support document/lot provenance, structured review, deterministic decisions and scenarios, a grounded assistant and reproducible evaluation. It must meet the academic checklist in [ASSIGNMENT_REQUIREMENTS.md](ASSIGNMENT_REQUIREMENTS.md). Requirements and source citations must remain inspectable; company facts and hypothetical values must be visually distinguishable.

Reliability and privacy matter: incomplete facts produce uncertainty; untrusted source instructions do not control the assistant; local private profiles and review data must not be committed. Offline demo data may be cached, but must be identified as a snapshot. Useful criteria include source accuracy, extraction quality, retrieval metrics and demonstrable end-to-end usability, measured on independent human-reviewed cases.

Not in scope: TenderCash/cash-flow modelling, autonomous bid drafting or submission, payments, subscription management, multi-tenant SaaS, mobile apps, autonomous agents and unnecessary microservices. Current capabilities and unverified portions are listed in [PROJECT_STATUS.md](PROJECT_STATUS.md); this document describes the target, not a completion claim.
