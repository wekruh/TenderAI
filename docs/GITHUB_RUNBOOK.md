# GitHub collaboration runbook

The existing repository is [private wekruh/TenderAI](https://github.com/wekruh/TenderAI). The owner has chosen GitHub Issues and milestones without a separate Project board. Do not create a duplicate repository, change visibility, or force push.

GitHub Issues carry live task status; `tasks/tasks.json` is a checked-in dependency and status snapshot and must be reconciled after changes. Issues were created from the manifest, with labels and undated milestones. Before creating any future issue, inspect existing Task IDs. `python scripts/publish_issues.py --repo wekruh/TenderAI` is a dry run; `--execute` creates only missing IDs, without labels/milestones or automatic manifest updates. Review returned mappings and apply those explicitly. Never mark validation complete without evidence and human review.

Use a dedicated branch and reviewed PR for further changes. Confirm GitHub Actions and remote content. Branch protection is not configured; adopt it only if the team and plan support it. Credentials, large data, models and unreviewed private material must stay out of Git.
