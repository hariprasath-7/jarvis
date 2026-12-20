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

## Phase 3.3 connector foundation addendum (2026-12-20)

The original architecture above is preserved. The DAYMARK connector foundation adds these concrete boundaries:

- **`integrations/credentials/`** — isolated AES-256-GCM encryption (`CredentialCipher`, versioned `v1.<nonce>.<ciphertext>` envelope, fresh nonce per encryption) and owner-scoped SQLAlchemy persistence (`CredentialStore`). Only ciphertext and non-secret validation metadata are stored; encryption fails closed when `JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY` is missing/invalid.
- **`integrations/daymark/client.py`** — bounded, GET-only `DaymarkHttpClient` using one shared `httpx.AsyncClient` per service. It validates/normalizes `JARVIS_DAYMARK_API_BASE_URL` (HTTPS in production; HTTP only for localhost development), sends the bearer credential only in the `Authorization` header, refuses redirects, never disables TLS verification, and maps remote failures to safe typed results. The client is closed during app lifespan shutdown.
- **`integrations/daymark/service.py`** — `DaymarkIntegrationService` orchestrates configure/replace, real connection validation (`GET /api/v1/integrations/external/projects?page=1&page_size=1`), disconnect, and status derivation. `connected` is reported only after a successful contract-conforming GET.
- **`api/dependencies.py` + `api/routes.py`** — connection-management endpoints under `/api/v1/integrations/daymark/` (`GET status`, `PUT/DELETE credentials`, `POST validate`). `require_owner_scope()` is the single server-side ownership boundary. Owner IDs from request bodies/query/headers are rejected or ignored.
- **Frontend** — `features/integrations/DaymarkStatusCard` provides masked credential entry, validation pending/success/error states, replace, and confirmed disconnect without persisting the credential in browser storage, URLs, logs, or query caches.

**Known architecture blocker:** the repository still has no JARVIS user authentication, sessions, or CSRF system. `require_owner_scope()` resolves the existing implicit local single-user workspace scope (`LOCAL_OWNER_SCOPE`), matching existing conversations/traces. Service-level owner-scope filtering is tested, but per-user multi-user authentication/ownership is not implemented; this connector foundation must remain on loopback until the authentication phase lands. It does not introduce a parallel identity mechanism. See [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md) and ADR-019/ADR-020 in [DECISIONS.md](DECISIONS.md).


## Phase 3.4 authentication and session addendum (2026-12-20)

The original architecture and the Phase 3.3 addendum above are preserved. This phase replaces the temporary implicit local owner scope with authenticated identity and adds these boundaries:

- **User and session persistence:** `users` (UUID id, normalized unique email, Argon2id `password_hash`, `is_active`, created/updated/last-login timestamps) and `user_sessions` (UUID id, `user_id` FK, unique SHA-256 `token_hash`, per-session `csrf_token`, timestamps, `expires_at`, `revoked_at`) tables are added additively through the existing `Database.create_schema()` convention. Existing conversations/messages/tool executions/integration credentials are preserved; no tables are dropped or reset.
- **`security/passwords.py`:** Argon2id via `argon2-cffi` (`PasswordHasher`, 64 MiB / 3 passes / 4 lanes, unique random salt per password, constant-time verification, dummy verification for unknown accounts, safe rehash check). Passwords are never logged, returned, or reversed.
- **`security/sessions.py`:** opaque 256-bit session tokens (`secrets.token_urlsafe(32)`) stored only as SHA-256 digests; random per-session CSRF tokens compared with `hmac.compare_digest`.
- **`services/auth.py`:** atomic one-time first-run setup (`INSERT ... SELECT ... WHERE NOT EXISTS (SELECT users.id)`; concurrent attempts yield exactly one account) gated on a server-configured `JARVIS_BOOTSTRAP_TOKEN` setup code; login with generic `invalid_credentials` failures for unknown/wrong/disabled accounts, session resolution with server-side expiry/revocation/active-account checks, session rotation on refresh (old token immediately invalid), and server-side revocation on logout. During initial bootstrap, unambiguous `owner_scope = 'local'` rows in conversations, messages, tool executions, and integration credentials are reassigned atomically to the new owner in the same transaction; `migrate_legacy_owner_scope()` is idempotent.
- **`api/auth_routes.py`:** `/api/v1/auth/setup-status`, `/setup`, `/login`, `/me`, `/refresh`, `/logout`. `POST /setup` requires the configured bootstrap token (constant-time compare; `503 bootstrap_not_configured` if unset, `403 invalid_bootstrap_token` if wrong) and there is no public registration endpoint. Login and setup attempts are rate-limited per direct client IP by `rate_limit.py` (bounded in-process sliding window; `429 rate_limited` + `Retry-After`). Raw session token only travels in the `jarvis_session` cookie (`HttpOnly`, `SameSite=Lax`, `Path=/api`, no `Domain`, lifetime configurable; `Secure` always enforced in production). Login/setup/refresh/logout responses also return the CSRF token and safe `UserPublic` fields.
- **`api/dependencies.py`:** `get_auth_context` resolves identity only from the validated server-side session cookie; `require_auth`; `require_owner_scope()` now returns the authenticated user's stable database ID (no fixed `"local"` value and no client-supplied identity); `require_csrf` validates the `X-CSRF-Token` header plus trusted `Origin`/`Referer`/`Sec-Fetch-Site` for mutations; `require_trusted_origin` protects pre-session setup/login from login CSRF. Wildcard CORS origins are rejected and credentialed CORS uses explicit configured origins.
- **Route protection:** public routes are `/api/v1/health`, `/api/v1/auth/setup-status`, `/api/v1/auth/setup`, and `/api/v1/auth/login`. All other application routes (providers, conversations, messages, tool executions, DAYMARK status/credentials/validate, `/auth/me`, `/auth/refresh`, `/auth/logout`) require a valid session; all mutations also require CSRF.
- **Owner-scoped services:** `ConversationService`, `TraceService`, `ChatService`, and DAYMARK credential operations require an explicit server-resolved owner scope equal to the authenticated user ID. Client-supplied owner fields/headers/query parameters are rejected or ignored. Unambiguous legacy `owner_scope = 'local'` rows are migrated to the initial owner atomically during bootstrap; any remaining `local` rows after an owner exists are preserved, hidden, and left to explicit operator reassignment rather than guessed.
- **Frontend:** `features/auth/` provides session restoration, one-time setup and login screens, in-memory CSRF state, and logout. `chat/api.ts` and `integrations/daymark.ts` send cookies (`credentials: "include"`) and attach `X-CSRF-Token` to mutations; 401 responses notify the auth hook to return to login. Session tokens remain in HttpOnly cookies and are never stored in browser storage.

**Remaining limitations:** no OAuth/social login, email verification, email password reset, multi-workspace/organization/RBAC, or admin UI; rate limiting is in-process/per-worker (login/setup only) and resets on restart, so shared/reverse-proxy limiting is needed for multi-worker deployments. Operator recovery from a lost password requires trusted local database access (documented in README). Passing authentication tests does not by itself establish production readiness; TLS/reverse-proxy/origin/backup operations still require review. See ADR-021/ADR-022/ADR-023 in [DECISIONS.md](DECISIONS.md) and [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md).

## Phase 3.5 DAYMARK read-only retrieval addendum (2026-12-20)

The original architecture and earlier addenda above are preserved. This phase extends the existing connector and ownership boundaries; it adds no write path, no new infrastructure, and no new dependency.

- **`integrations/daymark/client.py`:** adds `DaymarkHttpResult` and a bounded `get_json(path, credential, params)` method on the existing shared `httpx.AsyncClient`. Paths must start with `/api/v1/integrations/external/` and may not contain a query or fragment; parameters are passed separately; GET only; bearer token only in `Authorization`; redirects refused; TLS verification enabled; response JSON limited to 1,000,000 bytes; 401/403/404/405/422/429/5xx/3xx/transport failures map to safe categories. `validate_connection` behavior is unchanged.
- **`integrations/daymark/schemas.py`:** typed Pydantic models (`DaymarkTask`, `DaymarkProjectMilestone`, `DaymarkProject`, `DaymarkTaskList`, `DaymarkProjectList`, `DaymarkMilestoneList`) mirror the documented DAYMARK fields, enforce literal statuses/priorities, non-negative counts, `progress_percent` 0–100, list-length/total consistency, and paginated envelope page/page_size bounds. Extra upstream fields are ignored; malformed records fail closed.
- **`integrations/daymark/service.py`:** six owner-scoped async methods (`list_tasks`, `get_task`, `list_projects`, `get_project`, `list_project_milestones`, `get_project_milestone`). Each loads/decrypts only the authenticated owner's credential, validates page bounds and UUIDs, sends only documented filters (no owner/user parameters), verifies echoed pagination/IDs, parses typed models, and maps failures to safe `AppError` subclasses added in `errors.py`. Upstream auth failures update validation metadata; no automatic retries.
- **`api/routes.py`:** six GET-only authenticated routes under `/api/v1/integrations/daymark/` using `OwnerScopeDep`; no CSRF requirement for safe GETs. Query/path validation returns the standard 422 envelope before any upstream request.
- **Agent runtime:** `tools/context.py` introduces a `ContextVar`-based `ToolContext` carrying only the server-resolved `owner_scope` for the duration of a tool call. `ChatService` passes its authenticated `owner_scope` to `AgentRuntime.run`, which forwards it to `ToolExecutor.execute`; the context is reset in a `finally` block. Existing tools are unchanged. `tools/daymark_tools.py` registers five read-only, approval-free, 15-second-timeout tools bound to the app's `DaymarkIntegrationService`, with strict `extra="forbid"` argument models, bounded page sizes (max 25), UUID validation, concise structured `ToolResult.data`, and safe `ToolExecutionError` mapping. The model cannot supply URLs, credentials, headers, or owner IDs; calling without owner context fails safely.
- **`main.py`:** the DAYMARK service is constructed before the default registry so the five read-only tools are registered on the app's registry; the service is still closed on lifespan shutdown.
- **Frontend:** `integrations/daymark.ts` adds typed list/detail API helpers and `retryAfterSeconds` parsing; `DaymarkDataPanel.tsx` provides the accessible Tasks/Projects browser (pagination, expandable task/project/milestone details, loading/empty/error/disconnected states); `DaymarkStatusCard` exposes **Browse DAYMARK data** only when connected; `Sidebar`/`App` wire the panel, which is unmounted on close/logout and keyed by user ID so account changes cannot reuse cached data. Data lives only in component state; no browser storage is used.

**Remaining limitations:** no live DAYMARK instance verification was performed (tests use `httpx.MockTransport`); milestone lists are unpaginated per the documented contract; no write tools, sync, polling, webhooks, or caching layer exist. Strict schema validation means an incompatible live upstream response produces a safe `daymark_invalid_response`/`daymark_unexpected_response` error rather than a partial result. See [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md) and ADR-024 in [DECISIONS.md](DECISIONS.md).
