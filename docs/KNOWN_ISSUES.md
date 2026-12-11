# Known limitations

- Scoped retrieval filters by the selected procedure/lot/version dimensions and excludes unknown values only for those dimensions; document mappings still need verification. Citation checking and reliable insufficient-evidence handling are incomplete. See `RAG-004` and `RAG-006`.
- Candidate annotations are machine-generated and unreviewed; five partially reviewed records are not a validated dataset. Procedure/lot and document-version links remain incomplete (`DATA-001`, `DATA-002`). Candidate counts may vary by extraction library version.
- Local SQLite, Chroma, PDFs and model weights are excluded from Git. Bootstrap downloads official files; a changed document hash or unavailable source can block it. Existing review decisions are local.
- Review exports/imports are manual, compare IDs/source text and report conflicts without overwriting. Reviewer identity is not authenticated and simultaneous shared-DB editing is unverified. Only import a trusted teammate's export.
- The Streamlit prototype is not a validated full user journey and lacks access controls. CI checks and page startup do not establish end-to-end usability.
- The Akış interface is functional but unpolished: company facts and scenarios are entered as JSON, requirement status uses raw codes, and scenario results show counts only. Planned improvements are tracked in [issue #53](https://github.com/wekruh/TenderAI/issues/53).
- The ten-step MLX LoRA run was a smoke test with too little data; Windows CUDA training/inference and final adapter integration have not been verified.
- Twenty independent reviewed evaluation cases and required ablations have not been completed. No final assignment or phase validation has passed.
- Earlier research may include host-specific links and reflects previous test dates; do not treat it as current implementation evidence without checking.
