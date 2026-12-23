# Stage 13 — Independent evaluation pilot

## Scope and outcome

The frozen pilot contains 100 English questions across 10 public UK4 tender notices. Ninety are answerable in the notices and ten ask for unavailable post-award or supplier information. These are mostly short notice-field questions, not full specification or complex multi-document questions. The pilot does not establish general performance on complete tender packs.

The paired run used the existing Stage 12 runner and the same local model for C+ and the document knowledge-base route. No model training or default application change was made. All references were separated from inference inputs. Scores are provisional manual comparisons and have no independent human approval.

| Result | C+ | Stage 12 hybrid |
| --- | ---: | ---: |
| Fully correct | 34 | 59 |
| Partial | 3 | 6 |
| Wrong | 14 | 14 |
| Abstained | 49 | 21 |
| Fully correct with reference page match | 34 | 53 |

A page match is a location check and does not establish that every claim is supported. For the 90 answerable questions the full-correct counts are 34/90 and 59/90. Across all 100, correct abstention is 10/10 for C+ and 7/10 for hybrid. The hybrid answered three unanswerable questions incorrectly. All ten negative cases are supplier or post-award facts absent from the notice, limiting their diversity.

Paired full-correct changes comprise 26 gains and one loss. The loss was S13-047, where the hybrid cited pages 7–8 instead of the reference page 4. Page questions were credited for answers stating the correct content where the rubric accepted that interpretation. These judgments and the resulting counts remain subject to independent review.

## Retrieval and routing

For 90 answerable questions, exact document and physical page match in the first 1/3/5 items was 83/88/90 for existing search and 74/81/81 for knowledge-base evidence. The questions name the document in the input, so this does not measure retrieval across an unrestricted collection. The knowledge-base output answered 68 questions and routed 32 to the C+ fallback. Fallback outputs were scored identically to C+. Source-page match is not semantic entailment.

## Data provenance and limits

Official Find a Tender notice PDFs were downloaded from https://www.find-tender.service.gov.uk/Notice/ using the notice identifiers below. SHA-256 hashes, OCIDs and direct PDF URLs are in the private provenance.json. The accessible previous Stage caches yielded no matching hashes among 26 PDFs and no matching OCIDs in 471 text files. This check cannot rule out overlap with unavailable archives.

| Notice | Subject |
| --- | --- |
| [008689-2026](https://www.find-tender.service.gov.uk/Notice/008689-2026/PDF) | Transformer building |
| [010670-2025](https://www.find-tender.service.gov.uk/Notice/010670-2025/PDF) | Tree planting |
| [016642-2025](https://www.find-tender.service.gov.uk/Notice/016642-2025/PDF) | School meals |
| [036577-2025](https://www.find-tender.service.gov.uk/Notice/036577-2025/PDF) | Building works |
| [046510-2025](https://www.find-tender.service.gov.uk/Notice/046510-2025/PDF) | Grounds maintenance |
| [051145-2025](https://www.find-tender.service.gov.uk/Notice/051145-2025/PDF) | Bus framework |
| [080236-2025](https://www.find-tender.service.gov.uk/Notice/080236-2025/PDF) | Passenger transport |
| [000698-2026](https://www.find-tender.service.gov.uk/Notice/000698-2026/PDF) | Debt solution |
| [014993-2026](https://www.find-tender.service.gov.uk/Notice/014993-2026/PDF) | Cleaning |
| [074125-2025](https://www.find-tender.service.gov.uk/Notice/074125-2025/PDF) | HR and payroll software |

The dataset was frozen before inference. References and generated answers remain outside Git under %LOCALAPPDATA%/TenderAI-stage13. Questions largely use standardized notice fields and repeat question forms across documents. The provisional grading does not replace the required human review. The 75% full-correct and 5% wrong targets have not been met.

## Safety and reproduction

The Stage 12 runner was reused with Stage 13 frozen inputs. The final results are in run-v2/results.jsonl, prepared.jsonl and monitor.jsonl under the private directory. The final monitor has 236 samples, peak RAM 63.3%, minimum available RAM 5.59 GiB, peak commit 62.14%, peak GPU temperature 68°C and minimum free disk 90.97 GiB. No stop condition was recorded. Earlier outputs are retained separately and should not be mixed with run-v2.

Use the Stage 12 runner documented in [STAGE12-QA.md](STAGE12-QA.md) with the frozen Stage 13 question file and PDF directory. For inspection, count route and status in results.jsonl, compare references.json to prepared.jsonl hits by document SHA-256 and physical page, and inspect the monitor log. No private documents or raw results are committed.

The observed increase warrants a broader evaluation using full specifications, independent human-reviewed evidence, more diverse unanswerable questions and procedure-level reporting before changing the default system.
