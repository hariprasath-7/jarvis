# Git and Change-Management Rules

Workflow: [docs/DEVELOPMENT_WORKFLOW.md](../../docs/DEVELOPMENT_WORKFLOW.md) §5–§6; releases: [docs/RELEASE_STRATEGY.md](../../docs/RELEASE_STRATEGY.md).

- Inspect existing files and run `git status` before changing anything. Understand the current phase and scope.
- Make small, reviewable, focused changes. One roadmap phase or bounded task at a time; do not mix unrelated features.
- Do not create placeholder features or empty scaffolding directories.
- **Do not commit, push, tag, or create releases without explicit user approval.** Never force-push, rewrite shared history, or run destructive Git commands (`reset --hard`, `clean -f`, force push) without explicit approval.
- Never commit `.env`, secrets, credentials, local databases, or generated artifacts. Verify `.gitignore` coverage and review the diff before any commit.
- Do not modify DAYMARK (`D:\daymark`) or any repository other than JARVIS during JARVIS work.
- Never revert user changes or files you did not create unless explicitly requested; leave untracked user inputs untouched.
- Before a user-approved commit: review `git status` and `git diff`/staged diff, ensure docs/changelog/tests updated, and use a focused descriptive message. Conventional Commit prefixes are recommended (`feat:`, `fix:`, `docs:`, `test:`, `chore:`) but not yet enforced.
- `main` stays releasable; prefer short feature branches once implementation begins.
- Report final files created/modified/deleted, verification commands/results, and any unfinished work.
