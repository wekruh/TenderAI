# Local candidate review

The review page runs on the Windows host using CPU only. It binds to
`127.0.0.1` and does not provide a network or training export endpoint.
The source PDFs, candidate manifest and SQLite review database stay local.
Use a trusted local account. Reviewer names are self-reported and are not
authenticated.

## Start

From the repository root, use Python 3.11 with `pypdf` installed. The
existing isolated V5 environment includes it on the training host.

```powershell
$env:PYTHONUTF8 = "1"
& "$env:LOCALAPPDATA\TenderAI-v5\venv\Scripts\python.exe" -m scripts.local_review_ui `
  --manifest "$env:LOCALAPPDATA\TenderAI-v6-sources\review-candidates-v4.jsonl"
```

Open `http://127.0.0.1:8765` in the local browser. Stop with Ctrl+C.
Use `--port` if the port is occupied. At least 30 GiB free disk and
less than 90% system RAM use are required. Reviews default to
`%LOCALAPPDATA%/TenderAI-v6-review/reviews.sqlite`. An alternate
`--db` path must be local and outside the repository.

## Review

Inspect the English excerpt, PDF page, source hash, procedure, lot, version
and draft note. Unknown metadata and null expressions require attention.
Enter your reviewer name and inspect or edit the structured JSON.
Choose Approve, Reject, Edited or Unsure explicitly. Edited is a separate
decision and is not an approval. Approve and Edited require valid schema JSON.
Rights remain unconfirmed until independently checked.

Draft changes autosave locally after a short delay when JavaScript is
enabled. Decisions are saved only when a decision button is pressed.
Restarting with the same manifest and database resumes the last candidate.
If another tab changed the draft, reload before editing. A changed candidate
fingerprint starts a separate review. Existing decisions are retained.

The interface does not authenticate reviewers, verify semantic correctness
or grant training permission. Do not use AI-generated decisions as human
review. No training export is implemented.
