# Three-person collaboration quickstart

1. Anyone can clone the public repository; write access still requires an invitation. See [README.md](../README.md) for Python setup and bootstrap. macOS clean-clone setup was exercised; Windows remains to be verified.
2. Review `docs/tasks/tasks.json` for historical dependencies and agree on a task and owner before working. Check prerequisites against current evidence. The GitHub issue tracker was retired at submission; coordinate directly with the team.
3. Start from the agreed latest base, create a task branch, and ask your agent to read [AGENTS.md](../AGENTS.md) and [AI_ONBOARDING.md](AI_ONBOARDING.md), then the assigned task and relevant code. See [ONBOARDING_PROMPTS.md](ONBOARDING_PROMPTS.md). Avoid assigning a blocked task as if ready.
4. Run the tests relevant to the change, document the actual result, open a PR and ask another teammate to review. A human review and merge are needed before the task is considered complete. Do not assume GitHub branch protection is active.
5. Keep research PDFs, local SQLite/Chroma, model weights, secrets and private profile data out of Git. Each reviewer uses a local database; export and import trusted review files manually as described in [DATA_ACCESS.md](DATA_ACCESS.md). Imported reviewer names are not authenticated; resolve conflicts manually.

CI checks lightweight tests and task structure; it does not validate real-model quality, the full demo or university submission readiness. A current list of pending technical gaps is in [KNOWN_ISSUES.md](KNOWN_ISSUES.md).
