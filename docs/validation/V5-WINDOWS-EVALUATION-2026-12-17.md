# V5 Windows evaluation

The full-run best adapter was evaluated with the pinned Qwen2.5-3B-Instruct
revision, CUDA NF4 double quantization, greedy decoding and seed 42.
Synthetic evaluation used 256 new tokens and real evaluation used 320.
The 22 real excerpts were previously inspected during development and are
not an independent test. V3/V4 real results used 1.5B float16 on MPS;
V5 differs in base size, device and quantization.

| Real development metric | V3 | V4 | V5 | Initial target |
|---|---:|---:|---:|---:|
| Core F1 | 59.09% | 57.78% | 59.09% | 70% |
| Precision | 56.52% | — | 56.52% | 75% |
| Recall | 61.90% | — | 61.90% | 70% |
| Exact match | 18.18% | 22.73% | 27.27% | 35% |
| Schema validity | 86.36% | 81.82% | 77.27% | 95% |
| JSON validity | 100% | 100% | 100% | — |
| Field F1 | 72.73% | 66.67% | 72.73% | 80% |

V5 mandatory accuracy was 86.36% and logic-shape accuracy was 63.64%.
Logic-shape accuracy includes AND/OR structure. Unmatched predicted core
conditions account for 43.48% of predictions by condition count. This
reference disagreement is a proxy and does not establish hallucination.
Mean real inference latency was 3.29 seconds for V5 and 2.70 seconds for
the same-device base. CUDA peak allocated memory was 2,280,151,552 bytes
and peak reserved memory was 3,703,570,432 bytes across both runs.

| Synthetic test, 46 examples | V3 | V4 | V5 |
|---|---:|---:|---:|
| Core F1 | 95.93% | 95.31% | 100% |
| Exact match | 69.57% | 71.74% | 100% |
| Schema validity | 100% | 93.48% | 100% |

V5 synthetic performance does not establish real-world generalization.
All initial real targets were missed. The application default and model
options were left unchanged pending adequate real performance. Review
source-bound errors and collect independently reviewed, procedure-disjoint
examples before further tuning.

For example, `euspa_t5` retained one of two reference conditions,
`hpc_p2` matched none of three, and `hpc_sv1` produced three unmatched
conditions. `ec_parf` and `ec_patch` omitted the reference condition.
Five of 22 outputs failed schema validation.

## English PDF diagnostic

The application answer guard was exercised with the 3B base on three
hash-verified public PDFs, using page BM25 within a known document.
D02 missed the gold page and abstained. D05 and D06 retrieved the gold
page and returned cited source passages. This bounded diagnostic does not
validate the full hybrid retrieval pipeline or V5 QA performance.

## Reproduction and evidence

Run `finetune.colab_evaluate_v4` on the V4 synthetic split with the
V5 adapter, and `scripts/evaluate_real_extraction_v5.py` with
`--device cuda --four-bit`. Run `scripts/check_v5_pdf_qa.py` with
the pinned snapshot and a new output path. Raw predictions, settings,
metrics and logs are stored locally under
`%LOCALAPPDATA%/TenderAI-v5/{synthetic-eval,real-eval,pdf-qa.json}`.
They remain outside Git. Strict evaluation validation found 22/22
evidence quotes in 30 reviewed cases. Independent review remains pending.

Windows Python 3.11 regression: 266 tests run, 260 passed and 6 skipped.
Two symlink tests were skipped because Windows denied symlink creation.
The task validator reported 38 tasks, 14 requirements and zero errors.
Windows test cleanup now closes SQLite connections before removing temporary
files. Corpus integrity checks normalize Git checkout line endings before
comparing the pinned LF hashes.
