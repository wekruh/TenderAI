# Stage 20 — Frozen unseen-document evaluation

## Scope and evidence

The primary set contains 40 questions over five new UK4 notices, with 35 answerable and five absent from the notices. A separately reported supplemental set contains 16 questions over two detailed Legal Aid Agency ITT information documents, with 14 answerable and two absent. Questions, references, physical page references and rubric were frozen with SHA-256 manifests before predictions. All references remain unreviewed. The same researcher authored the questions and references. A second agent checked the references before the run. This is provisional assessment, not independent human approval.

The runner receives the known document and procedure scope. The two ITTs use local descriptive procedure identifiers because no OCID was verified. The source scout screened 229 prior PDFs for the primary set and checked prior identifiers and hashes for the supplemental set. No matches were found. This does not prove complete historical procedure independence. The primary set covers notices, and the supplemental set covers two ITTs from one authority. Neither represents all tender formats or open-corpus retrieval.

## Results

F is full, P partial, W wrong or unsupported, and N unanswered. Correct abstentions are included in N. An answer to an absent question is wrong. Equivalent wording is accepted when the requested role, units, qualifiers and complete requested list are preserved.

| Primary arm | F | P | W | N | Full with reference-page PDF span |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stage 12 | 26 | 0 | 5 | 9 | 22 |
| Stage 14 | 25 | 0 | 5 | 10 | 22 |
| Stage 16 | 26 | 0 | 4 | 10 | 23 |
| Stage 17 | 26 | 0 | 5 | 9 | 23 |
| Index rules | 4 | 0 | 0 | 36 | 4 |
| MiniLM | 5 | 0 | 2 | 33 | 5 |
| Stage 19 | 26 | 0 | 6 | 8 | 23 |

| Supplemental arm | F | P | W | N | Full with reference-page PDF span |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stage 12, 14, 16, 17 and 19, each | 9 | 1 | 4 | 2 | 4 |
| Index rules and MiniLM, each | 0 | 0 | 0 | 16 | 0 |

The primary Stage 19 full rate is 26/35 answerable, with one wrong answer to five absent questions. Supplemental Stage 19 is 9/14 answerable, with zero wrong answers to two absent questions. Together Stage 19 has 35 full, one partial, ten wrong and ten unanswered over 56 questions. It answers one of seven absent questions incorrectly. The combined answerable denominator is 49. These small samples give little assurance about false-answer rates.

## Paired differences and failures

Relative to Stage 19, Stage 12 gains one full answer and loses one on the primary set. Stage 14 loses one, and Stages 16 and 17 have the same full-answer set as Stage 19. Index rules lose 22 full answers and gain none. MiniLM gains one and loses 22. Neither new standalone router produces a full answer on the supplemental ITTs. All legacy answers on the supplemental set have the same provisional grades.

The primary errors include confusion of framework-wide and lot-specific values, use of a price criterion as pass/fail, and a contracting authority presented as a successful supplier. Stage 19 also returns the procurement category for a question about enterprise suitability. Other misses include electronic permission, a cross-page value and a mandatory criterion. The MiniLM gain is the framework-wide value. It still confuses a lot value with the overall value.

The supplemental errors include an incorrect expansion of SQ, a hypothetical bidder price used as if it were the maximum hourly rate, an excerpt without the requested deadline, and a numerical example treated as a universal cap. The office-address response omits the instruction to enter TBC. The bidder-price excerpt is graded wrong because it does not establish the maximum, even though the same number appears in the actual rule elsewhere. The unanswered outcome questions correctly abstained.

## Citation checks

The last column checks that a full answer has a quote matching the physical PDF text on the reference page for the correct document hash. Multiple required reference pages must all be covered. It is a location and span check. It does not establish that the quote supports the claim.

For example, primary 027 cites a heading before the requested list, 030 cites an unrelated lot description instead of the multi-lot permission, and 037 stops before the accreditation requirement. The source for 010 gives dates without the preceding label and 028 cites a Music Materials example for a framework-wide question. These require additional context. The table weights in 021 need row and hierarchy interpretation. Supplemental 007 cites a heading that ends before the list. A correct answer may have inadequate citations, and a matching span may support a wrong interpretation. Human review is required.

## Sources and rights

Primary notices are [009365-2025](https://www.find-tender.service.gov.uk/Notice/009365-2025), [012909-2025](https://www.find-tender.service.gov.uk/Notice/012909-2025), [020089-2026](https://www.find-tender.service.gov.uk/Notice/020089-2026), [033486-2025](https://www.find-tender.service.gov.uk/Notice/033486-2025), and [042654-2026](https://www.find-tender.service.gov.uk/Notice/042654-2026). The source copies were obtained through eTendersNI. The supplemental [Education ITT](https://assets.publishing.service.gov.uk/media/601c514b8fa8f514759de43f/IFA_CLA_Education_Services_from_April_2021_v1.pdf) and [Housing and Debt ITT](https://assets.publishing.service.gov.uk/media/63ecc76d8fa8f5612b499bf7/Housing_and_Debt_services_from_April_2023__005_.pdf) carry [OGL v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) notices excluding logos. Check document-specific third-party exclusions before reuse. Private PDFs, questions and outputs remain outside the repository.

## Reproduction and safeguards

The runner in `b212ba6` uses frozen inputs and scoped indexes. The model pass used a monitored local model. All 12 monitors completed cleanly. Peak observed RAM was 59.2%, commit 58.49%, GPU 67°C and 3494 MiB, with minimum available RAM 6.20 GiB and disk 87.80 GiB. The targeted regression passed 79 tests with zero skips. These are sampled resource measurements.

```powershell
python scripts/stage20_replay.py --results <part>/results.jsonl --prepared <part>/prepared.jsonl --index-dir <root>/primary-index --intents <part>/intents.jsonl --output <new-private-output>/replay.jsonl
```

Use the supplemental index for the ITT part. Replay uses saved intents and does not run the model. Use a new private output path. The private evaluation scripts and scores are in `%LOCALAPPDATA%/TenderAI-stage20`. The index and model must remain outside the repository.

Keep application defaults unchanged. More independent, procedure-disjoint questions, complete source validation and human review are needed before deployment.
