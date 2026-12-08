# GitHub setup runbook

The approved target owner is `wekruh`; do not create a public repository or change visibility. The connector can read repositories/issues but exposes no repository/Project creation; GitHub CLI is not installed or authenticated here. After installing the official `gh` CLI and authenticating with repository and Projects permissions:

1. Check for an existing intended `wekruh/TenderAI` private repository; do not overwrite or create a duplicate. Create a private repository only if none exists, with `gh repo create wekruh/TenderAI --private --source=. --remote=origin` (review output and authentication).
2. Push the reviewed safe branch with `git push -u origin main` only after a staged secret and license review. No force push.
3. Run `python scripts/publish_issues.py --repo wekruh/TenderAI` for a dry run; `--execute` creates only missing Task IDs. Script does not assign people, labels, milestones or Project membership and does not mutate tasks.json. Reconcile returned issue URLs into the manifest explicitly; GitHub Issues/Project become the status source after synchronization.
4. Create phase labels and milestones without due dates; create the development Project with status, priority, phase and task ID fields; add each issue and verify mappings. Actual Projects permissions must be checked. Never claim these actions occurred until verified.
5. Enable only branch protections available under the repository's plan and agreed by the team. Verify Actions results and inspect the remote contents. Keep validation tasks open until independently evidenced and reviewed.
