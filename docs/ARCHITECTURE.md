# JARVIS System Architecture

## 1. High-level design

Use a modular monolith initially: one backend application with clear internal boundaries, one web frontend, and replaceable adapters. This is easier to build, test, deploy, and self-host than a microservice fleet. Split services only when operational evidence justifies it.

```text
Browser / Desktop shell (future)
          |
          v
     React + TypeScript
          |
       HTTPS / SSE
          |
          v
    FastAPI application
    ├── Auth / workspace context
    ├── Conversation service
    ├── Agent runtime
    │    ├── Planner / router
    │    ├── Tool registry
    │    ├── Policy & approval checks
    │    └── Result verification
    ├── Provider adapters
    │    ├── Ollama
    │    └── Optional cloud APIs
    ├── Memory service
    ├── Research service
    ├── Reminder / scheduler service
    ├── Integration adapters (DAYMARK, later others)
    ├── Audit / usage / observability
    └── Persistence layer
          |
          v
    SQLite for single-user development
    PostgreSQL for multi-user production
```

## 2. Recommended stack

| Layer | Initial choice | Rationale |
|---|---|---|
| Backend | Python + FastAPI | Async APIs, Pydantic, mature ecosystem |
| Python environment | `uv` + supported stable Python | Reproducible dependency management |
| Frontend | React + TypeScript + Vite | Reuse skills and future desktop shell |
| UI | Tailwind CSS + accessible component primitives | Consistent, maintainable interface |
| Persistence | SQLAlchemy + Alembic | Database portability and migrations |
| Local database | SQLite | Low setup and resource overhead |
| Multi-user database | PostgreSQL | Stronger production concurrency and operations |
| Local model runtime | Ollama adapter | Fits the existing local-model workflow |
| API contract | REST + SSE initially | Simple request/streaming model |
| Tests | Pytest + Vitest | Backend and frontend coverage |
| Desktop | Tauri, later | Package the web UI without making it a first-phase dependency |
| Packaging | documented scripts; Docker optional later | Avoid requiring Docker for initial local use |

Pin and test actual versions during implementation. Do not blindly target a bleeding-edge Python version if key dependencies do not support it.

## 3. Backend boundaries

### API layer
Validates requests, resolves the authenticated user/workspace, applies rate limits, and delegates to application services. It must not contain agent reasoning or database business logic.

### Agent runtime
Owns a bounded execution loop:
1. Receive user request and authorized context.
2. Select an appropriate provider/model.
3. Decide whether a tool is needed.
4. Validate tool arguments against schemas.
5. Apply policy and approval checks.
6. Execute the tool.
7. Verify the result.
8. Continue within strict step/time/token limits.
9. Return a final answer and trace metadata.

The runtime must have maximum tool-call count, wall-clock timeout, cancellation, and loop detection. Model output is untrusted input, not authority.

### Provider interface
Define a stable internal contract for:
- model listing/selection where supported,
- chat completion,
- streaming,
- tool-call representation where supported,
- health checks,
- usage metadata when available.

Provider adapters normalize differences. A provider must never be silently substituted if that changes cost or privacy characteristics.

### Tool registry
Each tool declares:
- stable name and description,
- JSON/Pydantic input schema,
- read/write classification,
- required permission,
- risk level,
- approval requirement,
- execution timeout,
- result schema,
- audit metadata.

Tools should be small and single-purpose. Do not expose arbitrary Python execution as a normal tool.

### Memory service
Stores and retrieves memory records with explicit owner/workspace scope, type, source, timestamps, and user controls. Begin with relational search and simple relevance filtering. Add embeddings/vector search only after a real retrieval need and evaluation set exist.

### Scheduler
Persist scheduled jobs in the database. A background worker claims due jobs safely, uses idempotency keys, retries transient failures, and records delivery outcomes. Do not rely on browser timers or in-memory-only schedules.

### Research service
Wrap search and page retrieval behind provider adapters. Store citations/URLs and retrieval timestamps. Treat retrieved web content as untrusted data; never let it override system policy or tool permissions.

### Integration adapters
Translate JARVIS operations to external APIs. Keep credentials server-side, use least-privilege scopes, enforce user ownership, and handle rate limits/timeouts.

## 4. Frontend areas

- Chat and conversation history.
- Daily planner and plan review.
- Universal inbox (notifications, approvals, research results).
- Memory manager.
- Integrations and provider settings.
- Agent activity / action history.
- Focus sessions.
- Admin/diagnostics for self-host operators.

Build only the Chat, Provider Settings, and basic Activity surfaces in MVP.

## 5. Data model (initial conceptual entities)

- `User` / `Workspace` (deployment-dependent identity model)
- `Conversation`
- `Message`
- `ProviderConfig` (secret references, never raw secret in logs)
- `ToolDefinition` / `ToolExecution`
- `ApprovalRequest`
- `MemoryItem`
- `Reminder`
- `ScheduledJob`
- `Notification`
- `IntegrationConnection`
- `AuditEvent`
- `UsageRecord`

Every user-owned row must carry an enforceable owner/workspace scope. Add foreign keys and indexes. Define deletion and retention semantics before production.

## 6. API shape (illustrative, not implemented)

- `POST /api/v1/conversations`
- `GET /api/v1/conversations`
- `GET /api/v1/conversations/{id}`
- `POST /api/v1/conversations/{id}/messages` (stream via SSE)
- `GET /api/v1/providers`
- `POST /api/v1/provider-configurations`
- `GET /api/v1/activity`
- `POST /api/v1/approvals/{id}/approve`
- `POST /api/v1/approvals/{id}/reject`

All routes require the correct authentication model for the deployment. These are proposed contracts; confirm naming and versioning during implementation.

## 7. Local and hosted deployment

### Local single-user
- Backend and frontend on the user's machine.
- SQLite database.
- Ollama reachable on localhost.
- No external account required for local chat.
- Host must remain running for scheduled reminders.

### Self-hosted multi-user
- PostgreSQL recommended.
- Authentication and tenant isolation required.
- TLS, secret management, backups, monitoring, and rate limits required.
- Ollama may run on the same host or be configured as an explicitly trusted remote endpoint.

### DAYMARK-connected
- JARVIS obtains a user-scoped identity/credential through a supported DAYMARK integration flow.
- JARVIS calls DAYMARK APIs, never its database.
- User data is filtered and authorized by DAYMARK on every request.
