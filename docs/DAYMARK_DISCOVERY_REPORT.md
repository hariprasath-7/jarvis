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
