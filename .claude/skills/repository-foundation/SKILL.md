---
name: repository-foundation
description: Maintain JARVIS repository-level engineering hygiene such as .gitignore, .env.example, README navigation, GitHub templates, CI workflow proposal, and verification scripts. Use when changing root repository files, onboarding documentation, or CI/tooling configuration.
---

# Repository and Foundation Management

## When to use

- Editing root files: `README.md`, `AGENTS.md`, `CLAUDE.md`, `.gitignore`, `.env.example`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`.
- Updating `.github/` issue/PR templates or `.github/workflows/ci.yml`.
- Updating `scripts/check_docs.py`, `scripts/validate_workspace.py`, or `scripts/test_hooks.py`.
- Preparing repository hygiene for a new phase (without implementing application features).

## Required documents to read

1. [docs/REPOSITORY_STRUCTURE.md](../../../docs/REPOSITORY_STRUCTURE.md) — target layout and structure rules (do not scaffold placeholders).
2. [docs/DEVELOPMENT_WORKFLOW.md](../../../docs/DEVELOPMENT_WORKFLOW.md) — config, quality gates, Git workflow.
3. [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) §3, §8 — secret handling and reporting.
4. [docs/RELEASE_STRATEGY.md](../../../docs/RELEASE_STRATEGY.md) — license gating and release checklist.
5. [docs/BASELINE_REVIEW.md](../../../docs/BASELINE_REVIEW.md) — approved vs pending choices (license, port, config names).
6. [docs/AGENT_WORKSPACE.md](../../../docs/AGENT_WORKSPACE.md) when touching `.claude/` or hooks.

## Workflow

1. Inspect current root files and `git status`. Confirm the change does not step outside the current phase.
2. Check danger areas: `.env.example` must contain placeholders only; `.gitignore` must cover `.env`, secrets, Python/Node caches, local databases, logs; never add a `LICENSE` file while license is pending.
3. Make minimal, accurate edits. Keep root instructions concise and link to docs rather than duplicating large content. Update `docs/README.md`/root README navigation when adding documents.
4. Keep verification scripts stdlib-only and offline where possible; add tests in `scripts/test_hooks.py` for guard behaviour changes.
5. If editing CI, keep `permissions: contents: read`, use verified action versions, and leave future Phase 1 backend/frontend jobs commented/disabled until code exists. Do not claim the workflow ran on GitHub unless it did.
6. Run all workspace checks:
   - `python scripts/check_docs.py`
   - `python scripts/validate_workspace.py`
   - `python scripts/test_hooks.py`
7. Record changes in `CHANGELOG.md` when notable and update `docs/BASELINE_REVIEW.md` if a baseline doc was touched.

## Constraints and safety rules

- Do not create empty application directories (`backend/`, `frontend/`, `desktop/`, `e2e/`) before their phase.
- Do not add a software license or assume one in docs.
- Do not add unnecessary dependencies or `package.json`/`pyproject.toml` before application phases.
- Never put real credentials or machine-specific secrets in tracked files; do not commit `.env`.
- Do not modify `D:\daymark`, untracked PDF/zip inputs, or commit/push without approval.
- Do not grant broad Claude permissions in `.claude/settings.json`.

## Verification checklist

- [ ] All three workspace verification commands run and observed passing.
- [ ] `.env.example` has placeholders only; `.env` is ignored.
- [ ] No secrets or local machine configuration added (except documented public environment facts in the environment report).
- [ ] New/changed Markdown links resolve; README navigation updated if docs added.
- [ ] No license/placeholder app scaffolding added.
- [ ] `git status` reviewed; only intended files changed.

## Expected deliverables

- Minimal repository/tooling edits.
- Verification command output summary.
- List of files changed and any pending decisions or follow-ups.
