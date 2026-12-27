# Teammate setup: TenderAI demo on Windows

This guide sets up the offline TenderAI demo on a Windows PC. It is written so that a person or an AI assistant (Claude Code, Codex, ChatGPT) can follow it.

**Status:** steps 1 to 5 and the small model downloads in step 6 ran in a separate folder on the reference PC. All eight steps completed on a second PC on 25 December 2026. See "What has not been tested".

## For the AI assistant

**Goal:** install and start the TenderAI demo on this Windows PC, so that the user can open http://127.0.0.1:8501.

**Rules:**
- Do not change project code, `requirements-demo\*.txt`, or any pinned version or checksum.
- Do not install another torch version. Only `torch==2.7.1+cu128` is used.
- Do not delete existing folders. The setup only removes folders it created itself (they contain a file named `.tenderai-setup`).
- Run `scripts\setup_demo.ps1 -CheckOnly` first. Show the user the result and the plan.
- Ask the user before any large download. The full install downloads about 10 GB.
- If a step fails, read `%LOCALAPPDATA%\TenderAI-setup\setup.log`, match the error in the troubleshooting table below, and report it. Do not guess at fixes that are not in this guide.
- Do not run `git commit` or `git push` unless the user asks.

**Ready-made prompt for the user to paste:**

> Please set up the TenderAI demo on this PC by following docs\TEAMMATE_SETUP.md in the repository. Follow the rules in the "For the AI assistant" section. Start with the check only (`scripts\setup_demo.ps1 -CheckOnly`), show me the result, and wait for my OK before the install. If a step fails, read %LOCALAPPDATA%\TenderAI-setup\setup.log and tell me what to do.

## What you need

- Windows 10 or 11, 64-bit.
- An NVIDIA GPU with 8 GB of memory (recommended). 6 GB is the minimum and is untested.
- NVIDIA driver that supports CUDA 12.8 or newer. The check tells you if it does not.
- 16 GB of RAM recommended.
- About 60 GiB of free disk space on the drive that holds `%LOCALAPPDATA%`. The demo itself stops below 35 GiB free.
- About 10 GB of download.
- Access to the repository and to the release `demo-assets-v1`.

## Quick setup (4 steps)

1. **Get the code.** Clone or pull the `main` branch of the repository.
2. **Download the assets zip.** Download `TenderAI-demo-assets.zip` from https://github.com/wekruh/TenderAI/releases/tag/demo-assets-v1. Put it in the repository folder or in your Downloads folder.
3. **Run the installer.** Double-click `START_DEMO_SETUP.bat` in the repository folder. Wait until it says the setup finished. Type `Y` and press Enter if you want to start the demo right away.
4. **Start the demo.** Double-click `START_DEMO.bat`. When the server runs, open http://127.0.0.1:8501. Stop the demo with Ctrl+C in its window.

To check the PC without installing anything, run this in PowerShell from the repository folder:

```
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup_demo.ps1 -CheckOnly
```

If the zip is somewhere else, run the installer with `-Assets "C:\path\to\TenderAI-demo-assets.zip"`.

## What gets installed where

Sizes are estimates. All folders are below `%LOCALAPPDATA%`.

| Folder | What it holds | Source | Size (approx.) |
|---|---|---|---|
| `TenderAI-setup` | uv (pinned 0.12.1), Python 3.11.15 for uv, uv cache, download scratch, `setup.log` | GitHub release of uv; Python builds that uv downloads from GitHub | 3 GB |
| `TenderAI-v5\venv` | Python 3.11 environment with PyTorch 2.7.1+cu128 and model packages | PyTorch index (cu128) and PyPI, pinned in `requirements-demo\model.txt` | 9 GB |
| `TenderAI-app-check311` | App packages (Streamlit, Chroma, sentence-transformers and others) | PyPI, pinned in `requirements-demo\app.txt` | 1.5 GB |
| `TenderAI-retrieval-deps` | Retrieval packages added to the path | PyPI, pinned in `requirements-demo\retrieval.txt` | 0.2 GB |
| `TenderAI-retrieval-models` | MiniLM embedding model and MS MARCO cross-encoder | Hugging Face (public), pinned revisions | 0.3 GB |
| `TenderAI-setup\download` | Qwen2.5-3B-Instruct as downloaded; deleted after resharding | Hugging Face, revision `aa8e725...` | 6.2 GB (temporary) |
| `TenderAI-v8\sharded` | Resharded base model used by the demo (same weights, split for lower RAM use) | Made locally from the download | 6.2 GB |
| `TenderAI-v5\full-retry\adapter` | TenderAI LoRA adapter, LICENSE and NOTICE | Team assets zip | 0.13 GB |
| `TenderAI-final-rehearsal\demo-state-9docs` | Demo database, Chroma index, notices (nine public tender documents) | Team assets zip | 0.08 GB |
| `TenderAI-live-demo-state` | Working copy used by the launcher. Your saved profiles and scenarios go here. Created at first start. | Copied from the demo state | small |

The installer does not change your PATH, your user settings, or anything outside `%LOCALAPPDATA%` and the repository.

## Check that it works

Start the demo and use the three steps from `docs/DEMO.md`. Expected results:

1. **Source question (Live demo, step 5).** Ask: `What is the minimum annual turnover required?` Turn on **Generate an answer from these sources**. Expected: the cited passage is from page 17 of the EUROHPC/2026/OP/0004 document and mentions an average above EUR 650,000 over the last two years, or the latest year above EUR 650,000. The first answer can take about 11 seconds while the model loads. If the short answer is withheld, the page still shows the evidence. That is correct behaviour.
2. **Abstention.** Ask: `Which company won the EUROHPC/2026/OP/0004 contract?` Expected: the app says the sources do not establish a winner. It must not name a company.
3. **Requirement extraction (fine-tuned).** Open **Requirement extraction**, choose the EC_OP_2024_OP_0024 example, and turn on **Two-stage + schema (F, experimental)**. Expected: `turnover_average >= 12,000,000 EUR` with a 2-year window. The base model gives a different, less complete result. That difference is the point of the demo.

Draft requirements are not human-approved. Do not present the counts as verified.

## Troubleshooting

| Symptom or message | Cause | What to do |
|---|---|---|
| `nvidia-smi was not found` | No NVIDIA driver, or a non-NVIDIA GPU | Install the current NVIDIA driver. For a PC without an NVIDIA GPU, use the CPU backup (below). |
| `The NVIDIA driver supports CUDA ...; CUDA 12.8 is needed` | Old driver | Update the NVIDIA driver, then run the check again. |
| `CUDA is not available to PyTorch` in the final check | Driver or GPU problem | Update the driver. Otherwise use the CPU backup. |
| Script cannot run, or "running scripts is disabled" | PowerShell execution policy | Use the `.bat` file, or run the command with `-ExecutionPolicy Bypass` as shown in this guide. Do not change the policy for the whole machine. |
| Windows SmartScreen blocks the `.bat` file | The file was downloaded from the internet | Click **More info**, then **Run anyway**. Only do this for the repository copy you cloned. |
| `download was interrupted` or a network timeout | Unstable connection or proxy | Run the installer again. Finished steps are skipped and the Qwen download resumes. |
| `The assets zip SHA-256 does not match` | Incomplete or changed zip | Download the zip again from the release page. Do not edit `scripts\demo_assets.sha256`. |
| `does not match manifest.json` | Damaged file after unpacking | Delete the zip, download it again, and run the installer again. |
| `exists and does not match the assets` or `was not created by this setup` | A folder with the same name exists and is not from this setup | Rename or move that folder, then run the installer again. Nothing was deleted. |
| `Total RAM is ... 16 GB is recommended` | Less RAM than recommended | Close other programs. The demo has only been run on a 16 GB PC; a smaller PC is untested. |
| The launcher stops during use: free RAM below 1 GiB | Resource guard | Close other programs and start the demo again. This is a protection, not a bug. |
| `Monitor stopped owned job: commit reserve` | Windows commit memory (RAM plus page file) is above 80% | Restart the PC, close browsers and chat apps, and start the demo again with one browser tab. This is a protection, not a bug. |
| `Free disk ... GiB; ... GiB are needed` | Disk reserve | Free disk space. The demo stops when less than 35 GiB is free. |
| `Port 8501 is already in use` | Another Streamlit app is running | Stop it, or start the demo on another port: `scripts\start_demo.ps1 -Port 8502`. |
| Blank first page for 1 to 2 minutes | The model is loading | Wait. Then ask the first sample question. |
| `Filename too long` or path errors | Windows path length limit | Enable long paths in Windows (this needs an administrator; ask IT), then run the installer again. |
| Antivirus slows the install or quarantines a file | Real-time scanning | Wait and run the installer again. If a file is quarantined, note its name from the antivirus message and ask the team. Do not turn antivirus protection off. |
| `Insufficient resource headroom` or `Demo failed to start` | Memory or disk guard | Read the message, free memory or disk space, and start again. |

**CPU backup (no GPU, or CUDA not working):** run `scripts\start_demo.ps1 -Cpu` (or `START_DEMO.bat -Cpu`). It is slower and does not produce the generated short answer. Use it only as a backup.

## Uninstall

Stop the demo first. Then delete these folders in `%LOCALAPPDATA%` if you no longer need them:

- `TenderAI-setup` (installer, uv, logs)
- `TenderAI-v5`, `TenderAI-app-check311`, `TenderAI-retrieval-deps`, `TenderAI-retrieval-models`, `TenderAI-v8` (packages, models, resharded model)
- `TenderAI-final-rehearsal` (demo assets; check that it has the `.tenderai-setup` file before you delete it)
- `TenderAI-live-demo-state` (your saved demo data, profiles and scenarios; this is the only folder with your own entries)

The repository itself is not changed by the uninstall.

## Licence note

- The base model Qwen2.5-3B-Instruct is distributed under the **Qwen RESEARCH LICENSE AGREEMENT**. It is for non-commercial research use. The LICENSE and NOTICE files are kept with the adapter.
- The assets zip may be shared for non-commercial research and evaluation. Keep the LICENSE and NOTICE files with the adapter. The adapter was made by fine-tuning Qwen2.5-3B-Instruct (Improved using Qwen).
- The zip also holds text extracted from nine public tender documents. That text belongs to its publishers; check their terms before you reuse it.
- The README inside version 1 of the zip still says "Do not publish this zip". This note replaces it.
- The tender documents are public. Your profile and scenario data are not public, and the demo labels them as synthetic.

## What has not been tested

- A model answer from a new install. On 25 December 2026 all eight steps completed on a second PC (RTX 4060 Laptop, 16 GB RAM) and the app pages opened, but the monitor stopped the run with `commit reserve` while the model was loading and other programs were open.
- GPUs other than the NVIDIA GeForce RTX 4060 (8 GB) on the reference PC. A 6 GB GPU is untested.
- Other Windows PCs, other drivers and other antivirus products.
- The download and reshard steps on a second machine.

## Kısa özet

- **Ne yapılır:** Depoyu alın, `TenderAI-demo-assets.zip` dosyasını release sayfasından indirin, `START_DEMO_SETUP.bat` dosyasını çift tıklayın, sonra `START_DEMO.bat` ile demoyu başlatın ve tarayıcıda http://127.0.0.1:8501 adresini açın.
- **Gereksinimler:** Windows 10/11 (64 bit), NVIDIA GPU (8 GB önerilir), güncel sürücü (CUDA 12.8), 16 GB RAM ve yaklaşık 60 GiB boş disk.
- **Yapılmayanlar:** Kurulumun 8 adımı ikinci bir bilgisayarda tamamlandı ve uygulama açıldı. Yeni kurulumda model cevabı henüz doğrulanmadı: model yüklenirken `commit reserve` koruması devreye girdi. Takılırsa `setup.log` dosyasını ekibe gönderin. Başka GPU ve bilgisayarlar da test edilmedi.
- **Lisans:** Zip dosyası ticari olmayan araştırma ve değerlendirme için paylaşılabilir. Qwen2.5-3B-Instruct modeli Qwen Research License kapsamındadır. Zip içindeki dokuz kamu ihale belgesinden çıkarılmış metin yayıncılarına aittir; yeniden kullanmadan önce koşulları kontrol edin. Sürüm 1 zip dosyasındaki README hâlâ "Do not publish this zip" diyor; bu not onun yerini alır.
