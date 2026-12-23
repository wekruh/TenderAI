# Stage 3 model options

Current baseline is the local Qwen2.5-3B base (resharded revision aa8e72537993ba99e69dfaafa59ed015b17504d1), used without an adapter by C+. See [offline demo](../OFFLINE-DEMO.md). No alternative weights were downloaded or run.

| Model | License | Release | Approximate weight memory at 4 bits | Assessment |
|---|---|---|---|---|
| [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | Apache 2.0 | July 2025 | 2 GB raw | First candidate. Non-thinking instruction model, Qwen family, requires compatible Transformers and a new tokenizer. |
| [Phi-4-mini-instruct](https://huggingface.co/microsoft/Phi-4-mini-instruct) | MIT | February 2025 | 1.9 GB raw | Independent model family, English reasoning candidate. Check attention backend and prompt format on Windows. |
| [Gemma 3 4B IT](https://huggingface.co/google/gemma-3-4b-it) | Gemma terms | March 2025 | 2 GB raw | Additional comparison if terms are accepted. Multimodal model requires checking text-only loading compatibility. |

Figures approximate parameter count times 0.5 bytes. Quantization metadata, unquantized layers, CUDA allocations and KV cache add overhead. Actual VRAM and latency depend on context length and loader. FP16 weights alone require roughly 8 GB for 4B models, making 4-bit loading preferable on the 8 GB GPU. Official model cards describe capabilities; none establish TenderAI accuracy. Existing adapters cannot be transferred between model architectures.

## Suggested controlled test

Start with Qwen3 only after authorization for downloading weights. Compare against the current model on the same development questions and evidence, with matched prompts adapted to each tokenizer, fixed decoding and explicit abstention. Measure full, partial, wrong and abstained answers, citation support, latency and peak resources. Use the Stage 1 monitor and one GPU job, stopping at 85 C, 90% RAM or below 30 GB free disk. Keep a separate procedure-level blind set for final evaluation. Do not change defaults until evidence supports the change.

## 2026 model refresh

The following sizes are actual summed safetensors file sizes from the official Hugging Face model API (metadata only, checked 2026-12-20). They exclude ancillary files. Repository creation dates are not necessarily release dates.

| Official model | Repository created | License | Weight download, decimal GB | Decision |
|---|---|---|---:|---|
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) | 2026-02-27 | Apache 2.0 | 9.32 | Prefer for a new controlled comparison over Qwen3-4B. Hybrid attention and vision components require a compatible Transformers version and quantization test. |
| [Gemma 4 E2B IT](https://huggingface.co/google/gemma-4-E2B-it) | 2026-03-02 | Apache 2.0 | 10.25 | Independent family candidate. E2B denotes effective size, with about 5.1B including embeddings. Multimodal loader and memory overhead require testing. |
| [Gemma 4 E4B IT](https://huggingface.co/google/gemma-4-E4B-it) | 2026-03-02 | Apache 2.0 | 15.99 | Defer. About 8B including embeddings makes the 8 GB device and 16 GB host a tighter fit. |
| [Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B) | 2026-04-15 | Apache 2.0 | 71.90 | Exclude from local comparison. Active parameters are not total weights; even ideal 4-bit weights exceed GPU and host capacity. |

Qwen3.5-4B has a theoretical 2 GB at 4 bits for 4B parameters before overhead. Actual quantized storage and VRAM require a measured loader test. Gemma E2B similarly needs accounting for embeddings and encoders. The current Qwen2.5-3B remains the measured baseline. No new model was downloaded or evaluated. The newer cards do not demonstrate improved TenderAI accuracy.

Metadata endpoints [Qwen3.5](https://huggingface.co/api/models/Qwen/Qwen3.5-4B?blobs=true), [Gemma E2B](https://huggingface.co/api/models/google/gemma-4-E2B-it?blobs=true), [Gemma E4B](https://huggingface.co/api/models/google/gemma-4-E4B-it?blobs=true), [Qwen3.6](https://huggingface.co/api/models/Qwen/Qwen3.6-35B-A3B?blobs=true).

## Independent provisional grading recheck

The official Hugging Face revision endpoint confirms
[Qwen/Qwen2.5-3B-Instruct](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct)
at revision aa8e72537993ba99e69dfaafa59ed015b17504d1. The local cache has
the same repository name. The resharded local copy is derived from that
revision according to the project reshard record. This metadata check does
not independently verify every tensor.

A second reading of three generated answers against their supplied evidence
found uncertainties in the provisional grades. Question 10 repeats the
source's QES followed by 24, apparently a footnote marker. Treat as partial
pending inspection of the PDF typography. Question 11 first incorrectly
states that four takeover months are included without takeover, then gives
the correct 48/52 month distinction. Treat as partial because of the
contradiction. Question 19 correctly limits invoicing to work carried out
at unit prices, but shifts the litigation restriction from the case study
to work from the case study. Treat as partial pending human review.

These judgments would reduce full accuracy if previously graded full.
The reported 23/30 remains the original provisional tally until the complete
grading ledger is reconciled. Questions 12 and 17 also warrant review for
omitted conditions, including the three-year limit and criterion pass marks.
No human review is claimed.

If 10, 11 and 19 are moved from full to partial, the conservative
sensitivity tally is 20 full, 5 partial, 0 wrong and 5 abstained.
This is a sensitivity calculation pending reconciliation and human review.
