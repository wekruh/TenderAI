# Known issues

- Procedure/lot retrieval filters, verified citations and reliable insufficient-evidence behavior remain incomplete; results can cross tenders.
- 1,434 candidate annotations are unreviewed; five partially reviewed records are not a validated dataset. Lot and version links are incomplete.
- SQLite/Chroma and source PDFs are local, excluded from Git; bootstrap relies on local or separately acquired data.
- Streamlit prototype is not a verified end-to-end user workflow; review conflicts/access controls are missing.
- Ten-step MLX training is a smoke test, not the final fine-tuning experiment; Windows CUDA has not been tested.
- 20 independent evaluation cases and required ablations have not been completed.
- Prior research contains machine-specific paths; it is retained locally, not published without review.
