---
paths:
  - "backend/**/*.py"
---

# Python / FastAPI Backend Rules

Applies when backend code exists (Phase 1+). Read [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md), [docs/COMPONENT_BOUNDARIES.md](../../docs/COMPONENT_BOUNDARIES.md), [docs/DATA_ARCHITECTURE.md](../../docs/DATA_ARCHITECTURE.md), [docs/API_CONVENTIONS.md](../../docs/API_CONVENTIONS.md), and [docs/SECURITY_AND_PRIVACY.md](../../docs/SECURITY_AND_PRIVACY.md) before editing.

- Target Python 3.12+ syntax on the verified 3.14.6 dev interpreter (confirm pins in `pyproject.toml` when created; see ADR-013).
- Use type hints throughout. Prefer Pydantic v2 models for API schemas, separate from SQLAlchemy ORM models. Do not return ORM objects directly from routes.
- Keep business logic in services, not route handlers. API layer validates requests, resolves authenticated user/workspace server-side, applies rate limits, and delegates to services.
- Use dependency injection for database sessions, providers, search, and integration adapters so tests can substitute fakes.
- Resolve owner/workspace from authenticated identity only; never accept owner IDs from request payloads or query strings. Scope every read, update, delete, count, export, and background job.
- Use parameterized SQL only. Store timestamps in UTC; use timezone-aware datetime handling. Date-only values use `YYYY-MM-DD`.
- Schema changes go through Alembic migrations; review data-destructive migrations. Keep SQL portable between SQLite (local) and PostgreSQL (multi-user).
- Use the standard error envelope from [docs/API_CONVENTIONS.md](../../docs/API_CONVENTIONS.md); never leak stack traces, secrets, credentials, or internal paths in responses or logs.
- Provider/integration-specific code belongs inside its adapter module; DAYMARK code stays in `integrations/daymark`. Never access DAYMARK's database.
- Never silently switch providers or enable cloud inference. Log active provider/model metadata safely.
- Agent/tool code: validate arguments strictly, enforce permissions/approvals/limits in server-side policy, never execute arbitrary code/shell/filesystem tools by default.
- Run Ruff (lint/format) and Pytest once configured in Phase 1; report exact commands and results. Do not claim tests passed without observing output.
- Do not create empty placeholder packages; add modules only when a phase needs them.
