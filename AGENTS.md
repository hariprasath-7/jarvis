# AGENTS.md — JARVIS Engineering Instructions

This file is the canonical, cross-agent instruction file for JARVIS. `CLAUDE.md` imports it. Keep this file concise; detailed requirements live in `docs/` and `.claude/rules/`.

## 1. Project identity

JARVIS is an open-source, local-first, self-hostable personal AI assistant and productivity platform. It is more than a chatbot: the roadmap includes bounded tool use, planning, cited research, reviewable memory, reminders, focus sessions, learning support, project intelligence, and workflow automation.

It must work independently of DAYMARK. DAYMARK is an optional integration reachable only through authenticated APIs — never its database.

**Current phase: Phase 0 foundation only.** No application code exists. Do not pretend features are implemented.

## 2. Non-negotiable product rules

1. Local inference through Ollama is first-class; no paid API or subscription is required for the core local experience.
2. Never silently switch from local inference to a cloud/paid provider. The active provider and model must be visible.
3. Privacy, security, transparency, and user control come first. Data is isolated by authenticated user/workspace.
4. Model output, tool arguments, retrieved web content, uploaded files, and integration responses are **untrusted input**, never authority.
5. Tool use is bounded: schemas, read/write classification, permissions, approvals, timeouts, step limits, cancellation, loop detection, and audit logs.
6. Consequential writes and external side effects require explicit, exact-argument approval and are re-checked at execution time.
7. Never report an action as successful until the tool/API confirms success. Never invent endpoints, models, or fields.
8. DAYMARK data is accessed only through authenticated DAYMARK APIs. Do not modify DAYMARK or `D:\daymark`.
9. Do not finalize a software license (Apache-2.0 is a candidate, not approved) or add a `LICENSE` file without explicit human approval.
10. Do not install external skills, dependencies, or services without demonstrating need and recording provenance/license.

## 3. Documentation-first behaviour (mandatory)

1. Read the relevant docs before acting. Start with `docs/PRD.md`, `docs/ARCHITECTURE.md`, and `docs/DECISIONS.md`; then the topic-specific doc.
2. Baseline documents (`docs/PRODUCT_SPEC.md`, `docs/ARCHITECTURE.md`, `docs/REPOSITORY_STRUCTURE.md`, `docs/IMPLEMENTATION_ROADMAP.md`, `docs/SECURITY_AND_PRIVACY.md`, `docs/DAYMARK_INTEGRATION.md`, `docs/DEVELOPMENT_WORKFLOW.md`, the original `docs/DECISIONS.md` entries, and the original `docs/README.md` content) are the source of truth. Never silently contradict them.
3. Mark unverified assumptions as assumptions. Do not invent existing API endpoints, auth capabilities, or database models.
4. Record major architecture changes as ADRs in `docs/DECISIONS.md`. Record any change to baseline documents in `docs/BASELINE_REVIEW.md`.
5. Keep roadmap status accurate and update relevant docs when approved requirements change.
6. Do not duplicate large instructions across files; link to the canonical document instead.

## 4. Engineering workflow

For every task:

1. Read root instructions and the applicable rules/skills.
2. Read the relevant PRD, architecture, security, and roadmap sections.
3. Identify applicable skills in `.claude/skills/` and specialist agents in `.claude/agents/`.
4. Inspect the existing repository and code before changing anything.
5. Propose a small implementation plan.
6. Identify affected files and dependencies.
7. Implement only the approved/current-phase scope.
8. Add or update tests with the change.
9. Run the relevant verification commands.
10. Review the diff and security implications.
11. Update documentation and changelog where appropriate.
12. Report exact results: files changed, commands run, observed output, and anything unfinished.

Rules:

- One phase or bounded task at a time; do not implement multiple roadmap phases together.
- Small, reviewable changes. No placeholder features, no empty scaffolding directories, no single "do everything" commits.
- Do not commit or push without explicit user approval. Never force-push or rewrite shared history.
- Do not modify `D:\daymark` (or any repository other than JARVIS) during JARVIS work.
- Never claim a test, check, install, or verification succeeded unless it was actually run and its result observed.

## 5. Standards and security summary

- **Backend (Python/FastAPI, when it exists):** type hints, Pydantic v2 schemas separate from SQLAlchemy models, business logic in services (not route handlers), dependency injection for DB/providers/integrations, UTC timestamps, parameterized queries, Alembic migrations for schema changes. See `.claude/rules/python-backend.md`.
- **Frontend (React/TypeScript/Vite, when it exists):** strict TypeScript, accessible UI, visible provider/model state, loading/error/empty states, no secrets in `VITE_*` variables, tests with Vitest. See `.claude/rules/typescript-frontend.md`.
- **Security:** derive identity server-side, scope every query/mutation to the authenticated owner/workspace, keep secrets out of source/logs/errors, bind local services to localhost by default, validate tool inputs, and never expose unrestricted shell/filesystem access by default. See `.claude/rules/security.md`, `docs/SECURITY_AND_PRIVACY.md`, and `docs/THREAT_MODEL.md`.
- **Testing:** add tests for behaviour changes; include cross-user isolation, approval, prompt-injection, and secret-redaction tests where relevant. Report exact commands and results. See `.claude/rules/testing.md` and `docs/TESTING_STRATEGY.md`.
- **Dependencies:** do not add dependencies without justification. Verify compatibility and maintenance status before adopting. See `docs/TECH_STACK.md`.

## 6. Verification commands available in Phase 0

```text
python scripts/check_docs.py
python scripts/validate_workspace.py
python scripts/test_hooks.py
```

Once `backend/` and `frontend/` exist, use the commands documented in `docs/DEVELOPMENT_WORKFLOW.md` and the tool configuration added in that phase.

## 7. Agent workspace map

- Scoped rules: `.claude/rules/` (documentation, Python, TypeScript, security, testing, Git).
- Reusable skills: `.claude/skills/` — see `docs/AGENT_WORKSPACE.md` for the list and triggers.
- Specialist subagents: `.claude/agents/` — `software-architect`, `security-reviewer`, `test-quality-reviewer`, `documentation-reviewer` (all read-only reviewers).
- Hooks: `.claude/settings.json` and `.claude/hooks/` — guard destructive shell commands, protect secrets and outside-repo writes/reads, protect reference artifacts and guardrail files, and check documentation links after Markdown edits. PreToolUse security guards fail closed on process errors/timeouts (`onFailure: "block"`), deny malformed/incomplete hook input conservatively, and deny recursion-depth overflow; protected-file checks include directory-destination copy/move targets and recognized PowerShell colon-bound path parameters; however command parsing is heuristic and can be bypassed by unhandled shell/interpreter constructs (including encoded PowerShell and arbitrary scripts), broad Grep directory globs, and tools outside the configured matchers (e.g., MCP/browser). Hooks are not a security sandbox; OS permissions and human review remain required. See `docs/AGENT_WORKSPACE.md`.
- Deterministic verification scripts: `scripts/`.

## 8. Git discipline

- `main` stays releasable; use short feature branches.
- Commit only when the user explicitly asks. Review `git status` and `git diff` first.
- Never commit `.env`, credentials, tokens, local databases, or generated artifacts.
- Use focused commits with descriptive messages; Conventional Commit prefixes are recommended but not yet enforced.
- Do not include unrelated changes in a commit or rewrite shared history.

## 9. Pending human decisions

Do not decide these on your own: license selection, external skill installation, dependency installation of application stacks, enabling paid/cloud provider defaults, changing the API port decision, or committing/pushing Phase 0 work. See `docs/BASELINE_REVIEW.md` and `docs/DECISIONS.md`.
