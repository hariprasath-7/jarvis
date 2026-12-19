---
name: python-fastapi
description: Implement or review JARVIS backend features using Python, FastAPI, SQLAlchemy, Alembic, and Pydantic according to project boundaries, API conventions, and security rules. Use for backend APIs, services, persistence, migrations, and backend tests (Phase 1+).
---

# Python and FastAPI Engineering

## When to use

- Creating or changing files under `backend/` (routes, schemas, services, models, migrations, provider adapters, agent runtime modules) in an approved implementation phase.
- Reviewing backend code for architecture/security conformance.
- Note: Phase 0 has no backend; if `backend/` does not exist and the user has not approved Phase 1, stop and confirm scope.

## Required documents to read

1. [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md) §2–§3 — backend responsibilities and boundaries.
2. [docs/COMPONENT_BOUNDARIES.md](../../../docs/COMPONENT_BOUNDARIES.md) §2 — module ownership and dependency direction.
3. [docs/DATA_ARCHITECTURE.md](../../../docs/DATA_ARCHITECTURE.md) — ownership scoping, entities, migrations, secrets.
4. [docs/API_CONVENTIONS.md](../../../docs/API_CONVENTIONS.md) — base path, error envelope, pagination, SSE, auth assumptions.
5. [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) and [docs/THREAT_MODEL.md](../../../docs/THREAT_MODEL.md) — security invariants and threat IDs.
6. [docs/TECH_STACK.md](../../../docs/TECH_STACK.md) — verified Python/FastAPI package compatibility.
7. [docs/TESTING_STRATEGY.md](../../../docs/TESTING_STRATEGY.md) — test levels and security cases.
8. `.claude/rules/python-backend.md` and [docs/FEATURE_SPECIFICATIONS.md](../../../docs/FEATURE_SPECIFICATIONS.md) for the feature.

## Workflow

1. Confirm the task is within the approved phase and inspect existing backend code/config before editing. Check `pyproject.toml`/tool config once created; do not invent commands that do not exist.
2. Plan the slice: route → schema(s) → service → model/migration (if needed) → tests. Identify owner/workspace scope and authorization path for every read/write.
3. Implement API layer as thin validation/delegation: Pydantic v2 request/response schemas separate from SQLAlchemy models; resolve identity server-side; map errors to the standard envelope.
4. Put logic in services; use dependency injection for session/providers/integrations; use parameterized SQL and UTC timestamps; add Alembic migration for schema changes (reversible where practical, SQLite + PostgreSQL compatible).
5. For streaming (SSE), implement cancellation/error paths, persist final message before reporting completion, and keep provider credentials server-side. Never silently switch providers or enable cloud.
6. For tools/agent code, validate args strictly, enforce server-side policy/approval/limits, log redacted traces, verify results before success.
7. Write unit/integration/security tests with fake providers and temp SQLite DB; include cross-user and failure cases when relevant.
8. Run configured checks: `uv run ruff check`, `uv run ruff format --check`, `uv run pytest` (or documented equivalents). Fix failures; record exact output. Do not claim success without running.
9. Update docs/roadmap/changelog as needed; run `python scripts/check_docs.py` if docs changed.

## Constraints and safety rules

- Do not create placeholder packages or install dependencies without need/approval; respect Phase 0 boundary.
- Never trust client-supplied owner IDs; enforce authorization in services, not just routes.
- Never log or return secrets, tokens, raw credentials, or stack traces. Do not silently enable cloud inference.
- No unrestricted shell/filesystem/arbitrary-code tools; no direct DAYMARK database access.
- Do not hardcode machine-specific paths or model names; use typed configuration.
- Do not commit/push or modify DAYMARK. Do not run destructive Git/DB commands.
- If tests/config/tooling are missing, say so and propose the minimal setup rather than pretending it exists.

## Verification checklist

- [ ] Scope within approved phase; existing code inspected.
- [ ] Types/schemas/services/migrations follow boundaries; ownership scoping and authz covered by tests.
- [ ] Error envelope and safe error handling used; secrets excluded from logs/responses.
- [ ] Provider/tool rules respected (explicit provider, validation, approvals, limits, verified results).
- [ ] Tests added/updated and actually run; lint/format results observed.
- [ ] Docs/roadmap/changelog updated where needed; `scripts/check_docs.py` passes.

## Expected deliverables

- Backend implementation (only approved scope) with migrations and tests.
- Exact commands run and observed results (pass/fail counts, failures if any).
- Notes on files changed, security implications, docs updated, and remaining work.
