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
