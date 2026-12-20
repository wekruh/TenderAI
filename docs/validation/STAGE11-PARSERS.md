# Stage 11 — PDF parser comparison

## Scope

Four real tender PDFs, 113 pages processed by the existing parser and pdfplumber. Docling was evaluated on seven selected pages only, on CPU with one thread and OCR disabled. Original PDFs and raw outputs remain outside the repository in the local Stage11 workspace.

## Visual reference results

Telscombe pages 3, 6, 11 and 12 contain 14 task rows. Reference values were checked visually against rendered PDF pages, without human approval. Both price columns contain currency symbols only, with no numeric amounts.

| Measure | Existing | pdfplumber | Docling |
|---|---:|---:|---:|
| Quantity and frequency preserved | 14/14 | 12/14 in a single raw grid row | 14/14 |
| Section heading retained in normalized row | 11/14 | Not normalized | 14/14 via table header |
| Numeric price absent | 14/14 null | Currency symbols in cells | Currency symbols in cells |
| Selected text phrases found | 6/6 | 6/6 | 6/6 |

The existing parser includes SUB TOTAL in three descriptions. pdfplumber splits two December/February cells across physical rows and separates some hedge descriptions. Docling preserves the selected table cells and headers. These measures compare different output representations and do not establish end-to-end QA accuracy.

The six text phrases are from Wem p7, Shropshire p2 and Credenhill p9. Pages are physical, one-based. The Credenhill page contains no table. This is a small, deliberately selected sample from related service domains.

## Reproduction

Run `python -m unittest discover -s tests -p test_stage11_parse.py` and `python -m unittest discover -s tests -p test_stage11_docling.py`. The monitored launch entry points are `scripts/stage11_parse.py launch` and `scripts/stage11_monitor.py`. Supply the local manifest and work directory to the parser launcher. Docling uses `scripts/stage11_docling.py` inside the monitored job. See script arguments with `--help`.

## Resources and limits

The local monitor logs physical RAM, available RAM, commit, disk and GPU telemetry. The Docling page 11 log recorded 77.9% maximum RAM and 3.368 GiB minimum available RAM. No stop was recorded in the examined Stage11 logs. Docling used CPU and one thread. The previous Windows crash cause remains unconfirmed.

The sample lacks scanned PDFs and broad layout diversity. Table output and normalized rows need a common downstream evaluation. A larger held-out procedure sample and human-reviewed cell references are needed before changing defaults. No model training or application default change was made.
