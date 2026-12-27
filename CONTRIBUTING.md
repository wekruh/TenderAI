# Contributing

Read AGENTS.md and AI_ONBOARDING.md, select an unassigned ready task, verify dependencies and coordinate assignment with the team. Create `feature/TASK-ID-description`, `fix/`, `data/`, `experiment/`, `docs/` or `validation/` from the agreed base. Use Conventional Commits; keep one bounded task per PR. Run `python -m unittest discover -s tests -v` and `python scripts/validate_tasks.py`; include actual results, evidence, limitations and data/model changes in the PR. Independent review and merge are required before Done. Do not self-approve AI work.

Annotation requires a named human, source and page; record uncertainty and never commit sensitive company data. Experiments need fixed dataset versions, configurations, reproducible commands, raw results and failures. Phase and final validation follow docs/VALIDATION_FRAMEWORK.md. Protect private credentials and licensed documents; do not force-push or change repository visibility.
