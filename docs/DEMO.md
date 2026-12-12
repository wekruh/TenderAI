# Live demo guide (29–30 December 2026)

This guide is for the two presenters running TenderAI from a fresh clone. The app compares company facts with **examined criteria** only. Its extracted requirements are AI drafts, not human-reviewed records; unknown evidence is never counted as satisfied. The local dataset combines TED notices with nine public PDFs. Notice records and PDF requirements are not guaranteed to be automatically matched.

## Requirements and setup

- Python 3.11 or 3.12 (CI uses 3.12; the real-data run used 3.11) and about 15 GB of free disk space are recommended for PDFs, indexes, embedding weights, model packages, and optional generation. The first setup needs internet access to download nine hash-checked public PDFs and embedding models. Once cached, the demo can run offline unless you use live TED search or need missing downloads.
- Answer generation is optional. `requirements-model.txt` installs PyTorch/Transformers/PEFT; Qwen2.5-1.5B-Instruct downloads on first model use (~3 GB). CUDA on Linux or Windows can speed up generation when a compatible PyTorch/CUDA install is available. On a Mac, CPU generation works but answers can take 10–60 seconds and use about 7 GB RAM. Requirement extraction on **Şart çıkarma (fine-tuned)** also needs these model dependencies.
- From a shell, clone the repository and enter it:

```bash
git clone https://github.com/wekruh/TenderAI.git
cd TenderAI
# Linux/macOS
python3.11 -m venv .venv

# Windows PowerShell (use this instead of the line above)
py -3.11 -m venv .venv
```

Activate the environment:

```bash
# Linux/macOS
source .venv/bin/activate

# Windows PowerShell (use this instead of the line above)
.venv\Scripts\Activate.ps1
```

Install and prepare the data:

```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-model.txt  # optional: generation and extraction
python scripts/bootstrap.py --with-draft-requirements
```

The final bootstrap option imports labelled excerpts as `machine_extracted` drafts. They are machine-extracted, not human-reviewed, and must not be presented as reviewed requirements or used for training. To bootstrap without these excerpts, run `python scripts/bootstrap.py` instead. Bootstrap downloads nine official PDFs (six are ingested), verifies their recorded SHA-256 hashes, copies the TED sample, builds the local SQLite data and review queue, links sources, imports drafts when requested, and indexes both fixed and section chunks. The first run takes several minutes; allow extra time for network speed and model downloads. Bootstrap preserves local records and stops on a hash mismatch. See [data access notes](DATA_ACCESS.md).

To put Hugging Face downloads on a larger drive, set `HF_HOME` **before** starting the app, for example:

```bash
# Linux/macOS
export HF_HOME=/path/to/hf-cache

# Windows PowerShell
$env:HF_HOME = 'D:\hf-cache'
```

If supplied, the fine-tuned adapter belongs in `models/tenderai-adapter/` (the directory should contain `adapter_config.json` and adapter weights). Without it, base Qwen generation still works; extraction uses the base model and shows a missing-adapter warning. Fine-tuned adapter availability/integration is not required for the Akış walkthrough.

## Start the app

```bash
streamlit run app/main.py
```

Open the local URL printed by Streamlit, then choose **Akış** from the left **Modül** menu. For the live answer part, use a Linux/Windows machine whose PyTorch install detects its NVIDIA GPU (`torch.cuda.is_available()`); Windows CPU and CUDA generation are supported by the current Transformers model loader. The Mac CPU path is slower.

## Five-to-seven-minute Akış walkthrough

Before presenting, make sure bootstrap completed and the EuroHPC source PDF and procedure are present. Choose **Akış** and move through its five tabs:

1. **1. Şirket** (about 45 seconds): choose **Yeni şirket** in **Profil seçin veya oluşturun**. Enter a name such as `Demo SME`, leave **Temsili şirket** checked, and fill the form: **Ortalama yıllık ciro (son 2 yıl)** `500000`, **Son yıl cirosu** `600000`, **Para birimi** `EUR`. Click **Profil kaydet**. These are invented demonstration facts. The form writes the same facts the decision engine reads (`turnover_average` and `turnover_latest_year`, each `{"value": ..., "currency": "EUR"}`); the two-year window is part of the extracted criterion. Facts the form does not cover can be added under **Gelişmiş: tüm bilgileri JSON olarak düzenle**; for the same result you can paste:

   ```json
   {
     "turnover_average": {"value": 500000, "currency": "EUR"},
     "turnover_latest_year": {"value": 600000, "currency": "EUR"}
   }
   ```

2. **2. İlan** (about 30 seconds): type `EUROHPC/2026/OP/0004` into **İlanlarda ara**, then select the matching **Belgeli ve şartlı ihaleler** entry in **Prosedür seçin**.

3. **3. Şartlar** (about 45 seconds): the counts show 🟢 / 🔴 / ⚪ per status and a warning if criteria are unreviewed drafts. Open the turnover criterion from EuroHPC_admin page 17 under **Ayrıntılar**: it shows the quote, page, review status, the condition in words and why it has this status. It requires average yearly turnover over the last two financial years **above EUR 650,000, or** latest-year turnover **above EUR 650,000**. The demo facts (EUR 500,000 and EUR 600,000) make that examined criterion **🔴 Karşılanmıyor** (`not_satisfied`). Other criteria should remain **⚪ Bilinmiyor** (`unknown`) when their source, expression, or matching company facts are absent; unknown evidence is not presented as satisfied. Draft rows remain visibly unreviewed.

4. **4. Senaryo** (about 60 seconds): set **Senaryo adı** to `Turnover increase` and fill only **Son yıl cirosu** with `700000` (empty fields do not change; the JSON equivalent under **Gelişmiş** is `{"turnover_latest_year": {"value": 700000, "currency": "EUR"}}`). Click **Senaryoyu kaydet**, select `Turnover increase` in **Karşılaştırılacak senaryolar**, and click **Karşılaştır senaryoları**. The table under **Seçilen prosedür** shows every examined criterion with **Mevcut durum** and the scenario's status; the turnover criterion moves from 🔴 Karşılanmıyor to 🟢 Karşılanıyor ⬆ because the latest-year alternative is above EUR 650,000. The counts **Yeni karşılanan şartlar**, **Hâlâ karşılanmayan** and **Bilinmeyen** follow. With two or more scenarios a **Birleşik senaryo** column is added. The page warns that scenario facts are hypothetical; the result concerns examined criteria only.

5. **5. Soru** (about 2–3 minutes): enter `What is the minimum annual turnover required?` in **Sorunuz**, leave **Parça stratejisi** at **Sabit**, and click **Kaynakları ara**. The scoped search should return EuroHPC_admin page 17. If model dependencies are installed, enable **Bu kaynaklardan yanıt üret**, leave **Prompt** at **Gelişmiş (atıf ve belirsizlik)**, and click **Yanıt üret**. Show the answer and its source citation; read the cited page because model output is not automatically verified. Then replace the question with `Which company won the EUROHPC/2026/OP/0004 contract?`, click **Kaynakları ara**, enable generation if needed, and click **Yanıt üret**. The available examined tender documents do not identify a winner, so the expected response is **Yetersiz kanıt** or the unsupported-answer notice, not a named company.

**Optional:** In **Kaynaklı arama**, compare **Sabit** and **Bölüm** chunking; in **Şart çıkarma (fine-tuned)**, demonstrate extraction only if the adapter is present. These pages are outside the timed flow.

## Troubleshooting

- **`database is locked`:** close any other TenderAI/Streamlit process using this clone and restart the app. Keep the SQLite database on a local disk, not a synchronized/network folder.
- **Reranker non-finite warning:** this can occur on some CPU/model combinations. Continue if results render; disable **Yeniden sıralama** in Akış’s search question controls if retrieval is delayed or fails.
- **PDF missing or hash mismatch:** check network access and retry bootstrap. A mismatch means the downloaded/source file differs from the recorded version; do not overwrite or manually mark it verified. Check [data access notes](DATA_ACCESS.md).
- **Model too slow or GPU unavailable:** leave **Bu kaynaklardan yanıt üret** unchecked. Scoped search and examined-criteria comparisons work without generation. On Mac CPU, allow 10–60 seconds per answer and about 7 GB RAM.
- **Port already in use:** start on another port with `streamlit run app/main.py --server.port 8502` and open the URL Streamlit prints.
- **Adapter missing:** base-model generation still works. For fine-tuned extraction, place the supplied adapter files under `models/tenderai-adapter/`; otherwise skip the extraction demo.
