# Architecture Decisions and Assumptions

This is the initial decision log. Revisit decisions when implementation evidence requires it.

## ADR-001 — Separate JARVIS repository

**Decision:** JARVIS lives in its own repository, separate from DAYMARK.

**Reason:** independent open-source use, self-hosting, versioning, release cadence, and integrations beyond DAYMARK.

## ADR-002 — DAYMARK is an optional integration

**Decision:** JARVIS must work without DAYMARK. DAYMARK remains the source of truth for its own records.

**Reason:** users should be able to use JARVIS with other systems or standalone.

## ADR-003 — Free-first and local-first

**Decision:** no mandatory paid subscription or cloud API. Ollama/local inference is a first-class option; cloud providers are optional.

**Trade-off:** local inference depends on user hardware; hosted infrastructure and third-party APIs may still cost money.

## ADR-004 — Modular monolith first

**Decision:** one modular FastAPI backend rather than microservices.

**Reason:** lower operational complexity for an early-stage open-source project.

## ADR-005 — Own bounded agent runtime

**Decision:** implement a small, testable agent execution loop and tool registry before adopting a larger orchestration framework.

**Reason:** learn and control permissions, traces, limits, and provider compatibility. Re-evaluate frameworks if complexity grows.

## ADR-006 — SQLite locally, PostgreSQL for multi-user production

**Decision:** SQLite for the first local single-user development path; PostgreSQL for hosted/multi-user deployments.

**Reason:** reduce setup overhead while preserving a production-grade path. Validate migration and concurrency assumptions before production.

## ADR-007 — DAYMARK API only

**Decision:** no direct JARVIS access to DAYMARK's database.

**Reason:** preserve authorization, business logic, schema boundaries, and tenant isolation.

## ADR-008 — Approval before consequential writes

**Decision:** read-only first; writes require explicit approval.

**Reason:** prevent accidental changes caused by model errors, prompt injection, or ambiguous user intent.

## Open questions to resolve during Phase 0

- Final public project name and trademark/name availability.
- Exact supported Python and Node versions.
- License choice (Apache-2.0 is a candidate; review dependencies and goals first).
- DAYMARK authentication and multi-tenant readiness.
- Whether DAYMARK is intended to be centrally hosted, self-hosted by operators, or both.
- Which web search provider can be used under acceptable free-tier and licensing terms.
- First cloud provider adapter, if any.
- Secret encryption strategy for hosted multi-user deployment.
- Supported OS matrix for first public release.

## Phase 0 decisions added 2026-12-18

Original ADR-001 to ADR-008 above are preserved unchanged. New entries record Phase 0 engineering-foundation choices; items marked **Proposed** require approval and are also listed in `docs/BASELINE_REVIEW.md`.

### ADR-009 — Preserve baseline docs; layer companion documentation

**Status:** Accepted for Phase 0.

**Decision:** Treat the original documents in `docs/` as normative source of truth. Keep them verbatim except for additive status/navigation/ADR updates, and add focused companion documents that link back to the baseline. Record additive changes and proposed amendments in `docs/BASELINE_REVIEW.md`.

**Reason:** Satisfies documentation-first rules and avoids silently contradicting or overwriting requirements while building a detailed PRD, architecture companions, security analysis, and agent instructions.

### ADR-010 — Single canonical agent instruction file

**Status:** Accepted for Phase 0.

**Decision:** `AGENTS.md` is the canonical concise instruction set for coding agents. `CLAUDE.md` imports it with `@AGENTS.md` and adds only Claude Code workspace pointers. Detailed procedures live in `.claude/rules/` and `.claude/skills/`; requirements live in `docs/`.

**Reason:** Avoids duplication and drift between agent instruction files while supporting tools that read `AGENTS.md` and Claude Code's import mechanism.

### ADR-011 — Environment-variable configuration with `JARVIS_` prefix

**Status:** Proposed (pending approval; confirm in Phase 1).

**Decision:** Configuration uses environment variables, optionally seeded from a git-ignored `.env` file at repository root; variables use the `JARVIS_` prefix; public frontend values use `VITE_`. `.env.example` contains placeholders only. Local database default candidate is SQLite via `JARVIS_DATABASE_URL`.

**Trade-off:** Simple, portable, and container-friendly; no configuration module exists yet, so names/defaults must be confirmed when the backend is implemented. No secrets may appear in `VITE_` variables.

### ADR-012 — JARVIS API default port 8001

**Status:** Proposed (pending approval; relevant in Phase 1).

**Decision:** Use `127.0.0.1:8001` as the proposed default JARVIS API port on this development machine and keep it configurable (`JARVIS_API_PORT`). Port 8000 is occupied by a running DAYMARK API service. Frontend Vite proxy should target the configured JARVIS port.

**Reason:** Avoid collision with DAYMARK during local development while keeping JARVIS independently deployable and configurable. Baseline `DEVELOPMENT_WORKFLOW.md` example commands will be updated at Phase 1 once confirmed.

### ADR-013 — Python/Node development baseline and lockfile verification

**Status:** Proposed (partially verified; lock and test in Phase 1).

**Decision:** Develop on the installed Python 3.14.6 and Node 24.18.0; declare `requires-python >=3.12` in the backend when created; pin dependencies via `uv.lock` and `package-lock.json`. Recommend TypeScript 6.0.3 (not 7.1.2) for Phase 1 because current `typescript-eslint` 8.76.0 supports TypeScript `<6.1.0`.

**Reason:** Latest inspected Python packages advertise 3.14 support and SQLAlchemy publishes cp314 Windows wheels; Vite 8/Vitest 5 support Node 24. Actual install/build/lint tests are required in Phase 1 before finalizing pins.

### ADR-014 — No external skills installed in Phase 0

**Status:** Accepted for Phase 0.

**Decision:** Create project-specific skills under `.claude/skills/` and do not install third-party or Anthropic example skills/plugins yet. Record research provenance (official Claude Code docs; `anthropics/skills` at commit `c82f95bc9d46711013adb11f692bcd915f559ce0`; license ambiguity at repo root) in `docs/AGENT_WORKSPACE.md`. Any future installation requires source/version/license review and explicit approval.

**Reason:** Avoid unreviewed scripts/hooks/permission side effects and dependency on generic skills while project-specific workflows are young.

### ADR-015 — Deterministic guard hooks without broad permissions

**Status:** Accepted for Phase 0 (workspace tooling; not a product security boundary).

**Decision:** Enable three stdlib-only Python hooks in `.claude/settings.json`: destructive shell command guard, protected file-write guard, and Markdown documentation link check after edits. Grant no broad permissions; do not run expensive tests/formatters on every edit. Document behaviour, limitations, and testing in `docs/AGENT_WORKSPACE.md`.

**Historical note (Phase 0.3):** This decision is extended by ADR-016, which adds the fourth hook (`guard_secret_read.py`) and fail-closed PreToolUse settings; the current workspace has four hooks. Guardrail files are also write-protected by `guard_file_write.py` as documented in `docs/AGENT_WORKSPACE.md`.

**Reason:** Prevent common accidental destructive or secret-leaking actions during agent-assisted development while keeping hooks fast, transparent, and maintainable. Hooks are heuristics, not a sandbox.

## Phase 0 decision status (2026-12-18)

- **Resolved as fact:** DAYMARK currently lacks authentication/user ownership/tenant isolation; read-only discovery recorded in `docs/DAYMARK_DISCOVERY_REPORT.md`. Integration Phase 3 is blocked on DAYMARK-side prerequisites.
- **Still open (require human approval):** license choice; first cloud provider adapter; first web search provider; ADR-011 configuration names; ADR-012 port; ADR-013 final version pins; secret-at-rest encryption strategy for hosted deployment; retention/deletion durations; supported OS matrix; baseline Phase 0 commit; external skill installation (none installed).
- **Environment facts:** port 8000 occupied by DAYMARK; PostgreSQL (DAYMARK) on 5433; Ollama reachable on 11434 with `qwen2.5-coder:3b` and `qwen2.5:1.5b`; `uv` 0.5.9 older than latest.

## Phase 0.1 audit-remediation decisions (2026-12-18)

### ADR-016 — Fail-closed PreToolUse guards and secret-read guard

**Status:** Accepted for Phase 0.1 workspace tooling (does not replace ADR-015; extends it).

**Decision:** Add a fourth stdlib-only hook, `guard_secret_read.py`, on `PreToolUse` for `Read|Grep|Glob` to block secret file access while preserving `.env.example`. Configure `onFailure: "block"` on all three PreToolUse security guards (command, file-write, secret-read) so an internal error or timeout fails closed and visibly rather than silently disabling protection. Keep the PostToolUse documentation link check at `onFailure: "continue"` because it is advisory feedback and must not disrupt edits. Hooks remain heuristic guardrails, not sandboxes; remaining limitations (arbitrary interpreters, obfuscation, shell aliases/functions, encoded commands) are documented in `docs/AGENT_WORKSPACE.md`.

**Trade-off:** A broken hook or missing Python/Git Bash environment will block guarded tool calls until fixed; acceptable for security guards with clear stderr diagnostics. No broad permissions are granted.

### ADR-017 — Ignore original PDF/ZIP reference artifacts

**Status:** Accepted for Phase 0.1.

**Decision:** Add `/JARVIS_Implementation_Plan.pdf` and `/JARVIS_Markdown_Documentation.zip` to `.gitignore` and keep the original files intact on disk. The ZIP duplicates the preserved Markdown baseline and the PDF was not parsed; they are local reference inputs, not committed project content. Documented in `docs/BASELINE_REVIEW.md`.

**Reason:** Prevents duplicate reference copies from being swept into the initial commit while preserving the user's original files.
