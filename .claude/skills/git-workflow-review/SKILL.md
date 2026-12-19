---
name: git-workflow-review
description: Review working-tree changes, check scope and security implications, and prepare a clean diff summary or commit plan for JARVIS. Use before reporting task completion, reviewing diffs, or preparing a user-approved commit; never commits or pushes on its own.
---

# Git Workflow and Code Review

## When to use

- At the end of any task, before reporting results.
- When reviewing a diff for scope creep, secrets, unrelated changes, or documentation drift.
- When the user asks to prepare a commit (only after explicit approval to commit).

## Required documents to read

1. [docs/DEVELOPMENT_WORKFLOW.md](../../../docs/DEVELOPMENT_WORKFLOW.md) §5–§6 — Git workflow and agent instructions.
2. [docs/RELEASE_STRATEGY.md](../../../docs/RELEASE_STRATEGY.md) §5 — branching/change rules.
3. [docs/BASELINE_REVIEW.md](../../../docs/BASELINE_REVIEW.md) — pending approvals and baseline change records.
4. [AGENTS.md](../../../AGENTS.md) and `.claude/rules/git-and-change-management.md`.
5. [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) §3 for secret hygiene.

## Workflow

1. Run `git status --short` and `git diff` / `git diff --stat` (and `git diff --cached` if staged). If the repository has no commits yet, account for untracked files explicitly.
2. Check scope: every changed file should belong to the requested task/phase. Flag unrelated edits, placeholder scaffolding, or multi-phase bundling. Confirm the ignored local reference inputs (`JARVIS_Implementation_Plan.pdf`, `JARVIS_Markdown_Documentation.zip`) remain intact and are not staged.
3. Scan the diff for secrets/credentials/.env content, local machine configuration, private data, and generated artifacts. Verify `.env` is ignored (`git check-ignore -v .env`) and no real keys appear.
4. Verify required artifacts: tests added/updated and run (exact commands/results recorded honestly), docs/changelog/roadmap updated when needed, baseline preservation respected, ADR/baseline review updated for significant changes.
5. Check security implications: identity/owner scoping, untrusted content, tool approvals, logging redaction, no DAYMARK DB/modification, no silent cloud switching. For sensitive changes, recommend the read-only `security-reviewer` subagent.
6. Check Git hygiene: `main` branch awareness, no history rewrite, no force push; commit message ready (descriptive, focused; Conventional Commit prefix recommended).
7. If the user has explicitly approved committing: stage only intended files, verify staged diff, commit with a focused message, report the commit hash. Otherwise, stop before staging/committing and present the proposed commit message and status. Never push without separate explicit approval.
8. Produce final change statistics (`git diff --stat`, file list with created/modified/deleted) and final `git status`.

## Constraints and safety rules

- Never commit, push, tag, or create a release without explicit user approval; never force-push/reset hard/clean without approval.
- Never modify `D:\daymark` or other repos.
- Never commit secrets or `.env`.
- Do not revert user changes or delete untracked user files unless asked.
- Do not claim verification passed unless observed; include failures.
- Do not silently bundle unrelated changes into a commit.

## Verification checklist

- [ ] `git status` and diffs reviewed; changes scoped to the task.
- [ ] No secrets/generated artifacts/local secrets config included; `.env` ignored check.
- [ ] Tests/docs/changelog/baseline-review requirements satisfied or gaps reported.
- [ ] Security implications reviewed; blockers flagged.
- [ ] Commit/push approval explicitly obtained (or not performed and stated).
- [ ] Final file list, diff stats, git status, and verification results reported accurately.

## Expected deliverables

- Review summary: scope check, security notes, findings/blockers.
- File list created/modified/deleted, change statistics, final `git status`.
- Proposed commit message (and commit hash only if explicitly approved and created).
