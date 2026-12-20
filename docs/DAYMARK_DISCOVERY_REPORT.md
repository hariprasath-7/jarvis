# DAYMARK Integration — Discovery Report

**Inspection date:** 2026-12-18 (working-tree note added during Phase 0.1 audit remediation)
**Inspected repository:** `D:\daymark` (separate Git repository, branch/main HEAD `798f7c6`, commit message `15-12`)
**Method:** Read-only inspection of source files and documentation (`README.md`, DAYMARK's `D:\daymark\docs\API.md`, backend `app/` source listing, `grep` for auth/user/owner/tenant tokens, `pyproject.toml`, `docker-compose.yml`, `.env.example` with values redacted). `D:\daymark\.env` was **not** read. **No DAYMARK files were modified.** No live DAYMARK API calls were made except a health check (`GET http://127.0.0.1:8000/health` → healthy).

**Working-tree note:** During the Phase 0.1 audit, `D:\daymark` had pre-existing uncommitted working-tree modifications (including backend files and `README.md`) that were not made by JARVIS work. Re-checking the working tree found no auth/user/owner/tenant implementation, and `backend/app/main.py` still registered only the existing tasks/tags/projects routers. Findings below describe HEAD `798f7c6` plus the observed working tree; re-verify DAYMARK state before Phase 3.

This report records verified facts and gaps against the intended contract in [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md). The baseline contract remains the target; this report does not invent endpoints or claim readiness.

## 1. Executive verdict

**Integration readiness: NOT READY — BLOCKED.**

DAYMARK currently has **no authentication, no user/account model, no per-user ownership enforcement, and no tenant isolation** in its backend. Its existing `/api/v1` tasks/tags/projects/milestones endpoints are unauthenticated and operate on a shared global dataset. A compliant JARVIS read-only connector (roadmap Phase 3) must not be built until DAYMARK provides:

1. Authentication with a user-scoped credential flow usable by external clients (OAuth/OIDC-style preferred, or a dedicated scoped integration token with revocation).
2. An authenticated user/account model and ownership scoping on every task/project/milestone (and future) record.
3. Authorization tests proving User A cannot access User B's records.
4. Documented API contracts/scopes and a revocation/disconnect mechanism.

## 2. Discovery checklist (from `DAYMARK_INTEGRATION.md` §2)

| Required discovery item | Finding | Status / evidence |
|---|---|---|
| Authentication implementation and session/token lifecycle | **Absent.** No auth routers/middleware/dependencies; no login/session/JWT/OAuth code found. Backend dependency injection only uses `Depends(get_db)`. | Gap — `backend/app/main.py` includes only tasks, tags, projects routers + meta routes; grep for auth/jwt/login/token/oauth found only `Depends(get_db)` |
| User/account model and multi-user ownership enforcement | **Absent.** No `users`/`accounts` tables/router; models inspected (`Task`, and grep across `backend/app` and `backend/alembic`) contain no `user_id`/`owner`/`tenant` fields or queries. | Gap |
| API route list and versioning | Base prefix `/api/v1` (`settings.api_v1_prefix`). Meta: `GET /`, `GET /health` (static liveness; no DB probe). Implemented routers: tasks CRUD (+ pagination/search/filter/sort), tags CRUD + task-tag assignment, projects CRUD, project milestones CRUD. Pending per DAYMARK docs: subtasks/checklists/recurrence, schedule-blocks, learning, DSA, habits/focus, notes, analytics, settings/export/import. | Verified from DAYMARK's `D:\daymark\docs\API.md` and `backend/app/main.py` |
| Task, project, milestone, tag, and status schemas | Tasks: uuid id, title, description, status (`todo`/`in_progress`/`done`), priority (`low`/`medium`/`high`), `due_date`, `due_time`, nullable `project_id`, timestamps. Tags: id, name, normalized_name, timestamps. Projects: id, title, description, status (`planning`/`active`/`shipped`), repo_url, tech_stack, deadline, timestamps, computed milestones/progress. Milestones: id, project_id, title, is_completed, position, timestamps. | Verified from DAYMARK's `D:\daymark\docs\API.md` and models (`task.py` read; others listed/grepped) |
| Pagination, filtering, error conventions, rate limits | Collections: `{items,total,page,page_size}` with `page_size` max 100. Errors: `{"error":{"code","message","details"}}`; validation normalized to 422. Timestamps ISO 8601 UTC. **No rate limiting found.** | Verified from DAYMARK's `D:\daymark\docs\API.md`; rate limit gap |
| CORS and deployment topology | `CORS_ORIGINS` appears in `.env.example`, but `main.py` has **no CORS middleware** registered (dev uses Vite proxy per DAYMARK README). Deployment: local Docker Compose runs only PostgreSQL 16 (`127.0.0.1:5433`); backend runs on port 8000 (service healthy at `127.0.0.1:8000/health` during inspection); frontend Vite dev server with `/api` proxy. | Verified from `main.py`, `docker-compose.yml`, README |
| Existing audit/event mechanisms | No audit/event/usage model or endpoint found in current backend. | Gap |
| Tests proving User A cannot access User B's records | **Cannot exist** because there is no user/ownership concept. DAYMARK docs describe backend tests/API smoke tests, not tenant-isolation tests. | Gap |
| Integration credentials/token issuance/revocation | No integration/token/revocation endpoints or models found. | Gap |
| Multi-tenant readiness / ownership model | Single-user/global dataset. DAYMARK docs describe "personal productivity" app; no multi-user plan verified in code. | Gap |

## 3. What exists and is usable later (as observed, not approved as JARVIS contract)

- HTTP JSON API under `/api/v1` with documented tasks, tags, projects, and milestones CRUD.
- Consistent collection pagination and error envelope conventions (useful reference; JARVIS's own conventions are proposed independently in [API_CONVENTIONS.md](API_CONVENTIONS.md)).
- PostgreSQL 16 + Alembic foundation; tasks table and relations (`project_id` SET NULL, project milestones cascade).
- A partially implemented product: tasks UI/API integration and other modules are not implemented according to DAYMARK's README.

**Missing or unsupported relative to the desired capability matrix (`DAYMARK_INTEGRATION.md` §4):**

| Capability | Present endpoint today? | Notes |
|---|---|---|
| List current user's tasks | Endpoint exists (`GET /api/v1/tasks`) but **not user-scoped** | Unauthenticated global data; unsafe to integrate |
| Read task details | `GET /api/v1/tasks/{id}` exists; not user-scoped | Same |
| List current user's projects | `GET /api/v1/projects` exists; not user-scoped | Same |
| Read project milestones | `GET /api/v1/projects/{project_id}/milestones` exists; not user-scoped | Same |
| Summarize project status | Derived from projects/milestones; not user-scoped | Same |
| Create/update/complete/reschedule task | Create possible via existing `POST`/`PATCH` structurally, but **no auth/scopes/approval contract** | Not usable for integration — Phase 5 requires auth + scopes + approval |
| Delete records | `DELETE` exists, no auth; excluded initially per baseline | Do not integrate |
| Integration token issuance/revocation | Not present | Required prerequisite |
| Learning structures / other domains | Pending in DAYMARK roadmap | Missing APIs must be reported as unsupported, not mocked |

Note: endpoints above were identified from DAYMARK's source/docs, **not** by calling them. JARVIS must treat them as unverified external contracts until DAYMARK documents and secures them.

## 4. Prerequisites before JARVIS Phase 3 can start

**DAYMARK side:**

1. Implement authentication (session/token lifecycle) and a user/account model.
2. Enforce per-user ownership and authorization on all records and endpoints; add database ownership fields/constraints.
3. Provide a documented external-client auth flow with scopes, expiry/refresh, and revocation (preferred order in `DAYMARK_INTEGRATION.md` §3).
4. Publish a versioned API contract (paths, schemas, error meanings, pagination, rate limits) and CORS/config guidance.
5. Add tests proving cross-user access is denied and revocation works.

**JARVIS side (when unblocked):**

1. Confirm the integration contract and credential storage/encryption design (ADR + security review).
2. Implement HTTP-only adapter inside `integrations/daymark` with user-scoped credentials, timeouts, retries, pagination, rate-limit handling, and normalized minimal DTOs.
3. Register read-only tools (`daymark_list_my_tasks`, `daymark_get_task`, `daymark_list_my_projects`, `daymark_get_project`, `daymark_list_project_milestones` — names proposed in baseline, confirm at implementation) with permission metadata and audit tracing.
4. Add integration connection status/disconnect/revocation UI and cross-user/expired-credential tests.
5. Never connect to DAYMARK's PostgreSQL database (ADR-007); never use a global credential.

## 5. Constraints preserved from baseline

- DAYMARK remains source of truth for its own tasks/projects/milestones/learning records.
- JARVIS must remain fully usable with DAYMARK disconnected or absent.
- Missing DAYMARK APIs/features are documented as unsupported, never simulated or mocked as real.
- JARVIS must not modify DAYMARK repositories or database; integration goes through authenticated APIs only.
- A DAYMARK user must receive a separate isolated JARVIS workspace associated with their authenticated identity.

## 6. Unknowns to resolve with DAYMARK maintainers

- Whether DAYMARK is intended to be centrally hosted, self-hosted by operators, or both.
- Chosen authentication mechanism/session vs token model and multi-tenant architecture.
- Whether/when an external integration token or OAuth/OIDC flow will be provided, including scopes and revocation.
- Rate limits, versioning policy for external clients, and production CORS/domain topology.
- Learning/other module API availability timeline (not needed for initial read-only tasks/projects/milestones connector).

## 7. Phase 3.1 contract gate and safe groundwork (2026-12-20)

**Contract status: BLOCKED / NOT VERIFIED.** Per the Phase 3.1 boundary, `D:\daymark` was not accessed; this assessment relies only on the JARVIS repository baseline and the discovery findings above. No DAYMARK endpoint, authentication mechanism, credential format, user-scope model, or revocation contract is verified in JARVIS documentation.

Implemented independently safe groundwork only:

- `backend/app/integrations/daymark/` boundary with a typed, non-secret `DaymarkIntegrationStatus` and `DaymarkIntegrationService`.
- `GET /api/v1/integrations/daymark/status` reports `status: "blocked"`, `read_only: true`, `connected: false`, `contract_verified: false`, `credential_storage_ready: false`, empty `supported_capabilities`, and the list of missing prerequisites.
- `DaymarkIntegrationService.require_verified_contract()` fails closed with `integration_unavailable` (503) for any future data operation.
- Minimal sidebar status card shows DAYMARK as read-only and not connected; it provides no fake connect/disconnect action or sample data.
- No HTTP paths, DAYMARK client calls, credentials, OAuth/API-key flows, integration tables, connect/disconnect endpoints, or agent tools were implemented.

Still required before a read-only connector can be implemented:

1. Documented external authentication flow and credential format (OAuth/OIDC-style or scoped integration token), including expiry/refresh and revocation.
2. An authenticated DAYMARK user/account model with per-user ownership and tenant isolation enforced on every task/project/milestone endpoint, plus cross-user authorization tests.
3. A versioned API contract for the read endpoints (paths, response schemas, error formats), pagination, and rate-limit behaviour.
4. A safe JARVIS credential-storage/encryption design and disconnect/revocation flow.

Blocked Phase 3.1 steps: HTTP connector, connection/credential flow, read-only DAYMARK agent tools, pagination/rate-limit handling, and integration connection/disconnect UI. The integration must remain honestly marked not connected until the prerequisites above are verified.

## 8. Phase 3.2 source-code verification (2026-12-20)

**Inspection method:** Read-only inspection of `D:\daymark` source, tests, docs, and deployment files. No DAYMARK files were modified, no migrations or services were run, no `.env` was read, and no API requests were made. The DAYMARK working tree was already dirty before inspection (HEAD `58a118b`; pre-existing modified backend/docs/frontend files and untracked learning-tracker files). Findings below describe that observed working tree; DAYMARK `docs/DECISIONS.md` ADR-004 states “No authentication in v1: every endpoint operates on one implicit workspace. No login, no user table, no tokens.”

### 8.1 Verified DAYMARK architecture

- **Framework/routing:** FastAPI application in `backend/app/main.py` (lines 16–34) includes routers for tasks, tags, task-tags, projects, project milestones, schedule blocks, and learning under `settings.api_v1_prefix` (`/api/v1`, `backend/app/core/config.py` lines 27–31). Meta routes `GET /` and `GET /health` are static (`main.py` lines 37–51).
- **Dependency injection:** Each router uses only `DbSession = Annotated[Session, Depends(get_db)]` (`tasks.py` line 23, `projects.py` line 28, and the other routers). `get_db` (`backend/app/core/database.py` lines 48–57) opens a SQLAlchemy session and has no identity/auth dependency.
- **Frontend:** `frontend/src/lib/api.ts` calls `fetch` with only `Accept`/`Content-Type` headers (lines 148–171) and no Authorization or credentials option; it uses the same-origin `/api/v1` path via Vite/nginx forwarding (lines 3–17).
- **Deployment:** `docker-compose.yml` defines only PostgreSQL 16 bound to `127.0.0.1:5433`; README notes API/web Docker images are not yet implemented (lines 59, 125–126). Local development runs FastAPI on `127.0.0.1:8000` over HTTP (README lines 112–124).
- **Settings:** `backend/app/core/config.py` `Settings` contains only `app_name`, `env`, `api_v1_prefix`, `database_url`, and `timezone` — no auth, token, OAuth, secret-signing, CORS, TLS, or rate-limit settings.

### 8.2 Authentication and identity: NOT IMPLEMENTED

- No authentication middleware, dependency, route, session, token, OAuth, JWT, API-key, or login code was found in `backend/app/` (grep across routers/services/models/core; router dependencies are `get_db` only).
- No user/account model exists. `backend/app/models/__init__.py` exports Task, Tag, TaskTag, Project, ProjectMilestone, ScheduleBlock, and Learning models; none has `user_id`, `owner`, or tenant fields (e.g., `models/task.py` lines 33–76; `models/project.py` lines 40–98; `models/tag.py` lines 37–75; `models/schedule_block.py` lines 39–74; `models/learning.py`).
- DAYMARK’s own documentation confirms the deliberate decision: `docs/DECISIONS.md` ADR-004 (lines 29–39, “No authentication in v1… No login, no user table, no tokens”) and ADR-006 (lines 6–15, no multi-user support); `docs/ARCHITECTURE.md` lines 3–5 (“single-user… There is no authentication in v1: every endpoint operates on one implicit workspace”).
- The only “ownership” check in services is intra-workspace project↔milestone membership: `_get_milestone` (`services/projects.py` lines 167–183) filters by `id` and `project_id`; this does not establish user ownership.
- **Credentials:** No credential issuance, storage, expiry, refresh, rotation, revocation, or scoping exists. No external-client logout/disconnect contract exists.
- **Cross-user tests:** None exist and cannot exist without identity. `backend/tests/conftest.py` `ApiClient` (lines 20–46) sends requests with no auth headers; the `client` fixture (lines 66–80) overrides only `get_db`. `test_main.py` tests unauthenticated meta/404 routes only.

### 8.3 Verified read endpoint contract (existing endpoints are UNAUTHENTICATED and UNSCOPED)

All endpoints below currently require **no authentication** and operate on the single global workspace; they are **not safe for external read-only consumption until DAYMARK implements auth + ownership**. No endpoint is user-scoped. Write routes exist on the same routers (`POST`/`PATCH`/`DELETE`) with the same lack of auth.

#### Tasks (`backend/app/api/routers/tasks.py`, `services/tasks.py`, `models/task.py`, `schemas/task.py`)

- **List:** `GET /api/v1/tasks` — handler `list_tasks` (`tasks.py` lines 31–54; service `services/tasks.py` lines 59–108).
  - Query params: `page` (int ≥1, default 1), `page_size` (int 1–100, default 25), `search` (optional; case-insensitive escaped LIKE over `title`/`description`), `status` (`todo|in_progress|done`), `priority` (`low|medium|high`), `project_id` (UUID), `sort_by` (`created_at|updated_at|due_date|priority|status|title`, default `created_at`), `sort_order` (`asc|desc`, default `desc`).
  - Response 200: `TaskList` = `{items: [TaskRead], total: int, page: int, page_size: int}` (`schemas/task.py` lines 101–106).
  - `TaskRead` (`schemas/task.py` lines 93–98, `TaskBase` 37–44): `id` UUID, `title` (1–200, trimmed), `description` (nullable, max 2000), `status`, `priority`, `due_date` (`date|null`), `due_time` (`time|null`), `project_id` (`UUID|null`), `created_at`, `updated_at` UTC.
  - Errors: 422 validation envelope; no ownership filter in SQL (`select(Task)` at `services/tasks.py` lines 100–108).
- **Retrieve:** `GET /api/v1/tasks/{task_id}` — handler `get_task` (`tasks.py` lines 57–59; service `services/tasks.py` lines 111–115 uses `db.get(Task, task_id)` with no owner predicate).
  - Response 200 `TaskRead`; 404 standard `not_found` envelope with `details.task_id`; 422 malformed UUID.

#### Projects (`backend/app/api/routers/projects.py`, `services/projects.py`, `models/project.py`, `schemas/project.py`)

- **List:** `GET /api/v1/projects` — handler `list_projects` (`projects.py` lines 44–63; service `services/projects.py` lines 81–125).
  - Query params: `page` (≥1, default 1), `page_size` (1–100, default 25), `search`, `status` (`planning|active|shipped`), `sort_by` (`created_at|updated_at|title|status|deadline`, default `created_at`), `sort_order` (`asc|desc`, default `desc`).
  - Response 200: `ProjectList` = `{items: [ProjectRead], total, page, page_size}` (`schemas/project.py` lines 236–241).
  - `ProjectRead` (`schemas/project.py` lines 212–233, `ProjectBase` 78–100): `id` UUID, `title` (1–200), `description` (nullable max 2000), `status`, `repo_url` (nullable HTTP/HTTPS URL max 500), `tech_stack` (list[str], max 30 items, default []), `deadline` (`date|null`), `milestones` (`list[ProjectMilestoneRead]` ordered by `position, created_at, id`), `created_at`, `updated_at`, computed `milestones_total`, `milestones_completed`, `progress_percent`.
  - Errors: 422 validation; no user filter (`select(Project)` at `services/projects.py` lines 116–125).
- **Retrieve:** `GET /api/v1/projects/{project_id}` — handler `get_project` (`projects.py` lines 66–68; service `_load_project`/`get_project` lines 54–65/128–129 filters only by `Project.id`). Response 200 `ProjectRead`; 404 with `details.project_id`; 422 malformed UUID.

#### Project milestones (`backend/app/api/routers/projects.py` lines 82–118; `services/projects.py` lines 152–183; `models/project.py` lines 78–98; `schemas/project.py` lines 147–203)

- **List:** `GET /api/v1/projects/{project_id}/milestones` — handler `list_milestones` (`projects.py` lines 82–85).
  - No query parameters/pagination. Response 200: `ProjectMilestoneList` = `{project_id: UUID, items: [ProjectMilestoneRead], total: int}` (`schemas/project.py` lines 199–203), ordered `position ASC, created_at ASC, id ASC` (`services/projects.py` lines 154–162).
  - `ProjectMilestoneRead` (`schemas/project.py` lines 187–197): `id`, `project_id`, `title` (1–200), `is_completed` bool, `position` int ≥0, `created_at`, `updated_at`.
  - Errors: 404 with `details.project_id` when project missing (`_require_project` lines 68–72); 422 malformed UUID. Existence check is project-only, not user ownership.

### 8.4 Pagination, errors, rate limits, CORS, and TLS

- **Pagination:** Tasks and Projects list endpoints implement `page`/`page_size` (default 25, max 100), `offset/limit`, and deterministic tie-breaker `id ASC` (`services/tasks.py` lines 100–108; `services/projects.py` lines 116–125). Milestones list is unpaginated. `docs/API.md` documents the same.
- **Error envelope:** `backend/app/core/errors.py` defines `ApiError` (lines 17–51) with `{error:{code,message,details}}`, `NotFoundError`/`ConflictError` (54–67), normalized FastAPI validation 422 (`validation_error`, lines 84–95), and HTTP exception mapping (97–109). Errors do not include user-specific auth semantics because auth does not exist.
- **Rate limiting:** None implemented anywhere in backend settings, middleware, or routers.
- **CORS:** No `CORSMiddleware` is registered in `backend/app/main.py` and no CORS settings exist in `core/config.py`; browser dev traffic relies on Vite’s same-origin proxy. A server-to-server JARVIS connector would not be affected by browser CORS, but direct browser calls would need explicit policy later.
- **TLS:** No TLS configuration in DAYMARK app or Docker Compose; local dev is HTTP on `127.0.0.1:8000`. Production/external integration requires TLS termination (reverse proxy) before deployment.

### 8.5 Phase 3.2 implementation readiness decision

**BLOCKED.** Existing read endpoints cannot be safely used by JARVIS because there is no authentication, no user/account identity, no per-user ownership, no external credential or revocation contract, no read-only scopes, and no rate limiting. DAYMARK’s own docs describe a deliberate single-user/no-auth v1. No JARVIS connector or agent tools should be implemented against the current contract; see §7 for required DAYMARK changes and `docs/DAYMARK_INTEGRATION.md` Phase 3.2 addendum for the recommended contract.
