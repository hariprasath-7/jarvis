# CLAUDE.md — Claude Code Instructions for JARVIS

@AGENTS.md

The import above is the canonical project instruction set (`AGENTS.md`). Keep it concise and shared across coding agents; put detailed requirements in `docs/`, `.claude/rules/`, and `.claude/skills/`.

## Claude Code workspace

- **Scoped rules:** `.claude/rules/` — documentation, Python backend, TypeScript frontend, security, testing, Git/change management. Path-scoped rules load only when matching files are touched.
- **Skills:** `.claude/skills/` — start any non-trivial task with `/project-context` (or the relevant skill) to load required docs and workflow. See `docs/AGENT_WORKSPACE.md`.
- **Subagents:** `.claude/agents/` — read-only `software-architect`, `security-reviewer`, `test-quality-reviewer`, `documentation-reviewer`. Use them for independent review, not for writing changes.
- **Hooks:** `.claude/settings.json` enables four deterministic Python hooks: destructive-command guard (Bash/PowerShell), file-write guard (secrets/outside repo), secret-read guard (Read/Grep/Glob), and documentation link check after Markdown edits. PreToolUse security guards use `onFailure: "block"` (fail closed); they grant no permissions and must not be disabled or bypassed without explicit approval.
- **Baseline docs:** the original files in `docs/` are the source of truth. Preserve them; record proposed changes in `docs/BASELINE_REVIEW.md`.

## Current phase

Phase 0 engineering foundation only — no application implementation. Do not create `backend/`, `frontend/`, or other application scaffolding until the user approves the next phase. Do not commit or push without explicit approval.
