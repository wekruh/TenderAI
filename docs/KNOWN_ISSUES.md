# Known limitations

- Scoped retrieval filters by the selected procedure/lot/version dimensions and excludes unknown values only for those dimensions; document mappings still need verification. Citation checking and reliable insufficient-evidence handling are incomplete. See `RAG-004` and `RAG-006`.
- Candidate annotations are machine-generated and unreviewed; five partially reviewed records are not a validated dataset. Procedure/lot and document-version links remain incomplete (`DATA-001`, `DATA-002`). Candidate counts may vary by extraction library version.
- Local SQLite, Chroma, PDFs and model weights are excluded from Git. Bootstrap downloads official files; a changed document hash or unavailable source can block it. Existing review decisions are local.
- Review exports/imports are manual, compare IDs/source text and report conflicts without overwriting. Reviewer identity is not authenticated and simultaneous shared-DB editing is unverified. Only import a trusted teammate's export.
- The Streamlit prototype is not a validated full user journey and lacks access controls. CI checks and page startup do not establish end-to-end usability.
- The Akış interface uses form fields for common company facts and scenarios (JSON stays available for other facts), Turkish status labels, per-criterion details and a before/after scenario table (UI-003). It is still a single-user prototype; layout was checked at 1366×768 only.
- The initial ten-step MLX LoRA run was a smoke test with too little data. The later Windows CUDA V5 QLoRA training and application inference were exercised on an RTX 4060; quality and hardware generalization remain limited. See [training evidence](validation/V5-WINDOWS-TRAINING-2026-12-17.md) and [browser rehearsal](validation/FINAL-BROWSER-REHEARSAL-2026-12-19.md).
- Thirty evaluation cases were human-verified and run 2 contains comparative experiments. Independent review of end-to-end quality and phase reports remains pending. No final assignment validation has passed.
- Earlier research may include host-specific links and reflects previous test dates; do not treat it as current implementation evidence without checking.

- The 2026-12-16 presentation retrieval check found the exact gold page in
  10 of 13 top-five results with reranking. D03, D06 and D10 were missed.
  Answers may omit alternatives even with a valid citation. See
  [the rehearsal](validation/PRESENTATION-REHEARSAL-2026-12-17.md).
- The adapter can produce schema-valid but semantically incorrect comparisons.
  A narrow English threshold check catches some cases. Independent review of
  all extracted conditions is still required.

- Refusals on new tenders: on ten unused EU tenders, the first run refused 9 of 29 answerable questions. In 6 of these a word-overlap filter removed the right sentence before the model saw it. In 3 the model saw the right passage and did not choose it. The fallback search answers 3 more of these questions, but its effect on other tenders is not measured. See `results/heldout/README.md`.
- Award-weight clauses: none of the base, fine-tuned or two-step models gives the weight expression for the six award-weight clauses of the held-out set. The fine-tuned and two-step models return the award-criterion type with a null expression. Human review of extracted conditions is still required.
