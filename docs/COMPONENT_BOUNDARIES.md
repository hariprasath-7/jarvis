# JARVIS — Component Boundaries

**Status:** Phase 0 planning reference. Expands [ARCHITECTURE.md](ARCHITECTURE.md) §3–§4. No modules exist yet. This document defines ownership and dependency direction so Phase 1+ implementation keeps clear boundaries inside the modular monolith.

## 1. Boundary rules

1. **Modular monolith first** (ADR-004): one FastAPI backend process with internal modules, one web frontend, replaceable adapters. Split services only with operational evidence.
2. Dependencies point **inward**: API → application services → domain/policies → infrastructure adapters. Adapters never import route handlers or UI code.
3. Business logic lives in services, not route handlers. API schemas are separate from database models.
4. Provider-, search-, and integration-specific code stays inside its adapter module. DAYMARK-specific code stays inside `integrations/daymark`.
5. Prefer dependency injection for database sessions, providers, search, and integrations so tests can substitute fakes.
6. Each module owns its data access and enforces owner/workspace scoping; other modules do not query its tables directly without a defined service interface.
7. Secrets stay server-side. Frontend never receives provider credentials, integration tokens, or raw secret references.
8. Untrusted content crosses boundaries as data only; no component may treat model output, retrieved content, or tool output as instructions that alter policy.

Target directory placement follows the **target** tree in [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md); do not create placeholder packages before their phase.

## 2. Backend components

| Component | Future location (target) | Owns | May depend on | Must not |
|---|---|---|---|---|
| API layer | `backend/app/api/v1/` | HTTP routes, request validation, auth/workspace resolution, rate limiting, response serialization | Application services, schemas, auth dependencies | Contain agent reasoning or DB business logic; trust client-supplied owner IDs |
| Core / config / lifecycle | `backend/app/core/` | Typed settings, logging, dependency wiring, startup validation | stdlib, Pydantic settings, logging | Hardcode machine paths/model names; enable cloud silently |
| Persistence / DB | `backend/app/db/`, `backend/app/models/`, `alembic` | Engine/session, ORM models, migrations | SQLAlchemy, Alembic | Leak ORM models into API contracts; hold business rules |
| Conversation service | `backend/app/services/` (chat) | Conversation/message lifecycle, export/delete, history retrieval | Persistence, provider interface | Call providers directly from routes; store secrets in messages |
| Provider interface + adapters | `backend/app/providers/` (`base.py`, `ollama/`, future cloud) | Stable provider contract, normalization of streaming/tool calls/usage/health, adapter-specific config | HTTP client, settings | Silently substitute providers; import agent/tool logic; log credentials |
| Agent runtime | `backend/app/agent/runtime/`, `planning/`, `policies/`, `traces/` | Bounded loop, step/time/token limits, loop detection, cancellation, policy and approval checks, result verification, traces | Provider interface, tool registry, policy module, audit service | Execute tools without validation/policy; trust model output; bypass approvals |
| Tool registry + builtins | `backend/app/tools/` | Tool declarations/schemas, input validation, execution with timeout, result schema, classification/risk metadata | Policy checks, audit, narrowly scoped adapters | Expose arbitrary code/shell/filesystem execution by default; allow self-registration by model |
| Memory service | `backend/app/memory/` | Memory item lifecycle, owner/workspace scope, review/edit/delete/export, retrieval | Persistence | Retrieve across users/workspaces; add vector search without evaluation need |
| Research service | `backend/app/research/` | Search provider interface, retrieval adapters, citations, saved notes | HTTP client, untrusted-content handling, audit | Let retrieved content alter policy; ignore provider terms/robots/rate limits |
| Scheduler / reminders | `backend/app/scheduler/` | Persistent jobs, due-job claiming, idempotency keys, retries, delivery status, notification records | Persistence, notification channel abstraction | Rely on browser/in-memory timers; deliver duplicates without control |
| Integration adapters | `backend/app/integrations/` (e.g. `daymark/`) | External API translation, credentials server-side, pagination/timeouts/rate limits, normalized minimal data | HTTP client, secret handling, audit | Access DAYMARK's database; use a global credential across users; invent endpoints |
| Audit / usage / observability | `backend/app/core/` or service module | Security-relevant events, usage metadata, redaction, trace correlation | Persistence/logging | Store secrets/tokens/raw credentials in logs |

### 2.1 Component interface expectations (contracts to be defined in Phase 1+)

These are expected contract capabilities, not existing code or finalized signatures:

- **Provider interface:** model listing/selection where supported; chat completion; streaming; tool-call representation where supported; health check; usage metadata when available. Adapters normalize differences without changing cost/privacy semantics.
- **Tool contract:** metadata (name, description), strict input schema, read/write classification, required permission, risk level, approval requirement, timeout, result schema, audit metadata; execution returns verified structured result or structured failure.
- **Policy/approval boundary:** evaluates mode, tool permission, risk, and approval binding; denies by default where uncertain; re-checks authorization at execution time.
- **Integration adapter contract:** authenticated user-scoped credential per request, explicit unsupported-capability reporting, normalized minimal DTOs, failure surfaced accurately.

## 3. Frontend components

Target areas from [ARCHITECTURE.md](ARCHITECTURE.md) §4; MVP builds only **Chat**, **Provider Settings**, and **basic Activity**.

| Area | MVP? | Responsibility | Boundaries |
|---|---|---|---|
| Chat | Yes (Phase 1) | Conversation list, message thread, streaming rendering, cancellation, error/retry, mode indicator | No provider secrets; no direct provider calls; uses backend API/SSE |
| Provider settings | Yes (Phase 1) | Configure/select providers, show health/model/usage/cost disclosures, explicit cloud confirmation | Secrets submitted to backend only; never persisted in browser storage or `VITE_*` env |
| Activity / action history | Basic (Phase 1–2) | Display recent events/tool traces with redacted metadata | Read-only view; no policy decisions in UI |
| Approvals | Foundation (Phase 2) | Present exact action/target/arguments; approve/reject | Approval decision enforced server-side; UI cannot bypass |
| Planner / Universal inbox / Memory manager / Integrations / Focus / Admin diagnostics | Later phases | Per `ARCHITECTURE.md` and roadmap | Do not scaffold in Phase 0/1 |

Frontend boundaries:

- `features/<domain>/` owns domain UI, API client calls, hooks, and tests; shared primitives live in `components/` and `lib/`.
- Server state and validation come from the backend; UI never treats a write as complete until the API confirms it.
- Provider/model/mode state is displayed from server responses, not inferred locally.
- No secret values in bundles, logs, or analytics.

## 4. Desktop shell (future, Phase 9)

`desktop/` (Tauri) packages the stabilized web experience. It must not duplicate backend business logic or weaken security boundaries; it uses the same backend API/auth model and is added only after web stability ([REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md), [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) Phase 9).

## 5. Cross-cutting ownership

| Concern | Owner component | Rule |
|---|---|---|
| Auth / workspace resolution | API layer + auth service | Server-side identity only; every query/mutation scoped |
| Approval enforcement | Agent policy + service boundary | Enforced server-side, not just UI |
| Secret storage/encryption | Core config/secret service | Secret references only; encrypted at rest in hosted deployments |
| Audit events | Audit service | Redact sensitive fields; retention defined before production |
| Migrations | DB/Alembic | One migration path for SQLite and PostgreSQL; review data changes |
| Documentation updates | Each change owner | Update docs and roadmap status with behaviour changes |

## 6. Phase 0 current state

Only documentation, `.claude/` workspace, `.github/`, and `scripts/` exist. No component in this document is implemented. Verification scripts (`scripts/check_docs.py`, `scripts/validate_workspace.py`, `scripts/test_hooks.py`) are development tooling, not application components.
