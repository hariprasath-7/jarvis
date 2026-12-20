# JARVIS Implementation Roadmap

## Delivery strategy

Build a dependable vertical slice first. Do not build all folders, agent types, integrations, or UI pages before the first working flow. Every phase ends with tests, documentation, and a reviewable Git checkpoint.

## Phase 0 — Product and environment discovery

**Goal:** establish a reproducible baseline before coding.

Tasks:
- Choose repository name and check name/trademark conflicts before public branding.
- Create a separate JARVIS repository.
- Verify Python/uv, Node/npm, Git, and Ollama availability.
- Select a supported Python version based on dependency compatibility.
- Verify installed Ollama models and API health.
- Decide initial local database and configuration format.
- Inspect DAYMARK authentication, user model, API routes, task/project/milestone schemas, CORS, and deployment model.
- Record gaps; do not assume authentication or multi-tenancy exists.

Exit criteria:
- Clean repository and baseline commit.
- Environment report captured.
- Product and architecture decisions recorded.
- DAYMARK integration feasibility report completed.

## Phase 1 — Open-source foundation and local chat

**Goal:** a new user can run JARVIS locally and chat with a local model.

Tasks:
- Backend FastAPI application and configuration.
- Frontend React/TypeScript application.
- Health endpoint and provider status.
- Provider interface and Ollama adapter.
- Conversation/message persistence.
- Streaming chat via SSE.
- Basic chat UI and provider settings.
- Clear provider errors, cancellation, and timeouts.
- `.env.example`, setup guide, tests, CI baseline.

Exit criteria:
- Works without a cloud API key.
- Conversations survive restart.
- Streaming and failure cases tested.
- Setup verified from a clean environment.

## Phase 2 — Safe agent runtime and tool foundation

**Goal:** allow bounded, inspectable tool use.

Tasks:
- Tool interface and schema validation.
- Read-only sample tools.
- Bounded execution loop and cancellation.
- Tool-call traces and result verification.
- Permission model and risk classification.
- Approval request UI/API foundation.
- Prompt-injection and untrusted-content tests.

Exit criteria:
- Invalid arguments are rejected.
- Tool loops/timeouts are bounded.
- Every execution is traceable.
- No write tool runs without the required approval.

## Phase 3 — DAYMARK discovery and read-only connector

**Goal:** JARVIS can safely understand authorized DAYMARK information.

Tasks:
- Confirm DAYMARK auth and account ownership model.
- Define supported API contract and integration credential flow.
- Implement connector using HTTP APIs only.
- Read current user's tasks, projects, and milestones where endpoints exist.
- Add timeouts, retries, pagination, and rate-limit handling.
- Add integration status and disconnect controls.
- Add tenant isolation and cross-user access tests.

Exit criteria:
- JARVIS cannot read another user's DAYMARK data.
- Connector does not access DAYMARK database directly.
- Missing APIs are documented rather than simulated.
- Read-only behaviour is clearly labelled.

## Phase 4 — Daily planner and review

**Goal:** produce useful plans grounded in actual user data.

Tasks:
- Collect user work hours, availability, preferences, and planning horizon.
- Estimate duration only when clearly labelled as an estimate.
- Prioritize using deadlines, importance, dependencies, and user goals.
- Generate a proposed schedule with buffers and breaks.
- Show reasons and source records.
- Allow manual edits and plan approval.
- Save plans and track planned-versus-completed outcomes.

Exit criteria:
- No invented tasks or deadlines.
- User can inspect and edit the plan before applying it.
- Plan generation is deterministic enough to test with fixtures.
- Rescheduling is explicit and reversible where possible.

## Phase 5 — DAYMARK write actions and approvals

**Goal:** apply approved task/project changes through supported DAYMARK APIs.

Tasks:
- Verify write endpoints and auth scopes.
- Add narrowly scoped create/update/complete tools only where APIs exist.
- Require confirmation for writes.
- Use idempotency where supported.
- Record before/after details and API result.
- Handle conflicts and partial failures.
- Add undo/compensation strategy where feasible.

Exit criteria:
- No direct database writes.
- Every write has user, action, target, approval, and result in audit history.
- Failed writes are not reported as successful.
- Destructive or ambiguous actions require explicit confirmation.

## Phase 6 — Memory and research

**Goal:** add user-controlled continuity and cited research.

Tasks:
- Memory item schema, retrieval, review/edit/delete/export.
- User/project scope enforcement.
- Search provider interface and one initial implementation.
- Source retrieval, citations, dates, and saved research notes.
- Treat retrieved content as untrusted.
- Add evaluation examples for retrieval quality and citation correctness.

Exit criteria:
- Users can inspect and delete stored memory.
- Research claims link to sources.
- Provider quotas and costs are visible.
- No cross-user memory retrieval.

## Phase 7 — Reminders, notifications, focus

**Goal:** reliable background productivity support.

Tasks:
- Persistent scheduler and worker.
- One-time and recurring reminder models.
- Time zones, quiet hours, snooze, and deduplication.
- In-app notification inbox.
- Delivery retries and status.
- Focus timer and session records.
- Document always-on host requirement for self-hosted reminders.

Exit criteria:
- Jobs survive application restart.
- Duplicate delivery is controlled.
- Delivery failures are visible and retry safely.
- Time-zone and daylight-saving behaviour tested.

## Phase 8 — Learning, workflows, project intelligence

**Goal:** broaden the assistant after the core is reliable.

Tasks:
- Learning paths and practice/revision flows.
- Project summaries and blockers grounded in connector data.
- Small built-in workflow templates.
- Workflow run history, pause, retry, and approval.
- Analytics with transparent definitions.

Exit criteria:
- Every summary identifies its data source/time.
- Automations have bounded permissions.
- User can pause and inspect workflow runs.

## Phase 9 — Desktop, advanced integrations, public release

**Goal:** expand access and prepare stable public distribution.

Tasks:
- Tauri desktop packaging after web app stabilizes.
- Optional calendar, GitHub, email, MCP integrations.
- Optional voice interface.
- Cross-platform installation testing.
- Backup/restore, migration, upgrade and troubleshooting docs.
- Security review and release checklist.
- Choose license after reviewing dependencies and contribution goals.

Exit criteria:
- Reproducible install and upgrade path.
- CI green on declared supported platforms.
- Security and privacy docs published.
- `v0.1.0` scope remains achievable; later capabilities ship in subsequent versions.

## Priority order

**Do first:** Phase 0 → Phase 1 → Phase 2.

**Then:** Phase 3 → Phase 4 → Phase 5.

**Later:** Phase 6 → Phase 7 → Phase 8 → Phase 9.

Do not start desktop packaging, voice, multi-agent orchestration, or a visual automation builder before the core runtime, data model, permissions, and tests are stable.

## Phase 0 status (2026-12-18)

This section records progress against the original Phase 0 tasks above; the plan itself is unchanged.

| Phase 0 item | Status | Evidence / note |
|---|---|---|
| Choose repository name and check name/trademark conflicts before public branding | Not verified | Repository is `D:\jarvis` with remote `origin`; trademark/name availability not checked |
| Create a separate JARVIS repository | Verified | `D:\jarvis` is a separate Git repository from `D:\daymark`; no commits yet |
| Verify Python/uv, Node/npm, Git, and Ollama availability | Done | `docs/ENVIRONMENT_REPORT.md` (Python 3.14.6, Node 24.18.0, npm 11.16.0, uv 0.5.9, Git 2.54.0, Ollama 0.40.14; Docker 29.7.2 optional) |
| Select a supported Python version based on dependency compatibility | Partially done / proposed | Python 3.14.6 dev baseline with `>=3.12` proposed; registry compatibility researched; actual `uv lock` pending Phase 1 (ADR-013 Proposed) |
| Verify installed Ollama models and API health | Partially done | API version and model tags verified (`qwen2.5-coder:3b`, `qwen2.5:1.5b`); generation/inference not exercised |
| Decide initial local database and configuration format | Proposed | SQLite (ADR-006 baseline) and `JARVIS_` env config proposed (ADR-011 Proposed); `.env.example` created; no app configuration code yet |
| Inspect DAYMARK authentication, user model, API routes, task/project/milestone schemas, CORS, and deployment model | Done (read-only) | `docs/DAYMARK_DISCOVERY_REPORT.md` — no auth/user ownership/tenancy currently exists; existing routes/schemas/deployment documented |
| Record gaps; do not assume authentication or multi-tenancy exists | Done | Gaps recorded; DAYMARK Phase 3 integration is blocked on DAYMARK-side auth + user scoping |

**Exit criteria status:**

- Clean repository and baseline commit → working tree prepared; **baseline commit not created pending explicit approval (status as of 2026-12-18)**.
- Environment report captured → done (`docs/ENVIRONMENT_REPORT.md`).
- Product and architecture decisions recorded → baseline + Phase 0 companion docs + ADRs appended (`docs/DECISIONS.md`; proposed items pending approval).
- DAYMARK integration feasibility report completed → done (`docs/DAYMARK_DISCOVERY_REPORT.md`; feasibility: not ready / blocked).

**Engineering-foundation deliverables added in this pass:** PRD and feature specifications, architecture companions, security threat model, data/API/testing/release docs, `AGENTS.md`/`CLAUDE.md`, scoped rules, 12 skills, 4 read-only subagents, 4 deterministic hooks, verification scripts, GitHub issue/PR templates, and CI workflow proposal. **No application implementation (Phase 1) has started.**

## Phase 0.1 clarification — Phase 4 independence (2026-12-18)

JARVIS daily and weekly planning (Phase 4) can proceed using local or user-entered data (tasks, goals, availability, preferences) while DAYMARK integration remains blocked on DAYMARK-side authentication, user ownership, scoped credentials, and tenant-isolation prerequisites. DAYMARK remains optional: Phase 4 must not be blocked on DAYMARK availability, and JARVIS must remain useful without DAYMARK. Phase 3 (DAYMARK read-only) and Phase 5 (DAYMARK writes) stay blocked until those external prerequisites exist. Original roadmap ordering and phases above are preserved unchanged.

## Phase 3.3 status (2026-12-20)

DAYMARK Phase 3.3/3.4 implemented user accounts, tenant ownership, and read-only `dmi_...` integration credentials with the `/api/v1/integrations/external/` API. JARVIS Phase 3.3 connector foundation now implements:

- Server-side credential encryption (AES-256-GCM; `JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY`, fail-closed when unavailable), owner-scoped credential persistence (`integration_credentials` table), and session-free GET-only HTTP client.
- Connection-management API: `GET /api/v1/integrations/daymark/status`, `PUT/DELETE /api/v1/integrations/daymark/credentials`, `POST /api/v1/integrations/daymark/validate`.
- Real validation via `GET /api/v1/integrations/external/projects?page=1&page_size=1`, safe error mapping, and status states (`not_configured`, `configured`, `connected`, `invalid_credentials`, `insufficient_scope`, `account_disabled`, `unavailable`, `error`).
- Sidebar management UI (masked input, validate, replace, confirmed disconnect, error states) and backend/frontend tests.

**Remaining for Phase 3:** DAYMARK task/project/milestone retrieval APIs and agent-facing read-only capabilities (next phase). **Blocker:** JARVIS has no multi-user authentication/session/CSRF system; integration routes use the existing implicit local single-user owner scope through `require_owner_scope()` and must stay on loopback until an authentication phase replaces it. Original Phase 3 outline above is unchanged; see [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md) and ADR-020.


## Phase 3.4 status (2026-12-20)

JARVIS authentication, session management, and CSRF security are implemented:

- Minimal `users` and `user_sessions` tables added additively; existing conversations, tool traces, and DAYMARK credentials preserved. Unambiguous legacy `owner_scope = 'local'` rows are migrated atomically to the initial owner during bootstrap; any remaining `local` rows after an owner exists stay hidden for explicit operator reassignment.
- Deliberate one-time bootstrap requiring server-side `JARVIS_BOOTSTRAP_TOKEN` (fail closed when unset; registration disabled by default), Argon2id passwords, opaque server-side sessions with SHA-256 token digests, HttpOnly `SameSite=Lax` cookie (`Secure` enforced in production, configurable lifetime), login/logout/session restoration, refresh token rotation, expiry/revocation/disabled-account rejection, and bounded in-process rate limiting on login/setup (`429` + `Retry-After`; multi-worker limitation documented).
- Session-bound `X-CSRF-Token` CSRF protection with constant-time validation on all authenticated mutations; trusted-origin checks for login/setup/logout/refresh; all private API routes require authentication (public: health, setup-status, setup, login).
- `require_owner_scope()` now returns the authenticated user ID; DAYMARK credential operations and conversations/traces are owner-scoped with API-level two-user isolation tests.
- React setup/login/session-restoration/logout experience with in-memory CSRF state and no session token access from JavaScript; backend and frontend tests updated/expanded.

**Still pending:** DAYMARK task/project/milestone retrieval APIs and agent tools (next phase); no OAuth/email-reset/RBAC/admin UI or distributed/shared rate-limit store yet. Passing automated tests is not a production-readiness claim; TLS/reverse-proxy/origin configuration and backup/recovery operations remain operator responsibilities. See [ARCHITECTURE.md](ARCHITECTURE.md) and ADR-021/ADR-022/ADR-023 in [DECISIONS.md](DECISIONS.md).

## Phase 3.5 status (2026-12-20)

DAYMARK read-only retrieval is implemented (GET-only; no write integration):

- Authenticated JARVIS endpoints: `GET /api/v1/integrations/daymark/tasks`, `GET .../tasks/{task_id}`, `GET .../projects`, `GET .../projects/{project_id}`, `GET .../projects/{project_id}/milestones`, `GET .../projects/{project_id}/milestones/{milestone_id}`. Owner identity derives only from the authenticated session; stored credentials are decrypted server-side; client-supplied owner IDs are never accepted.
- Typed Pydantic validation of the documented DAYMARK `TaskRead`, `ProjectRead`, `ProjectMilestoneRead`, and pagination envelopes; bounded pagination (`page >= 1`, `page_size` 1–100 default 25); documented filters/sort fields only; 1 MB response cap; strict failure (`daymark_invalid_response`/`daymark_unexpected_response`) on malformed or mismatched responses; safe mapping for 401/403/404/405/422/429/5xx/timeouts/network/redirects with no raw bodies or retries.
- Frontend `DaymarkDataPanel` read-only browser launched from the connected DAYMARK card: Tasks/Projects tabs, pagination, expandable task/project/milestone details, loading/empty/error/disconnected states, accessible modal/tab controls, in-memory only state cleared on close/logout/account change.
- Five read-only agent tools (`daymark_list_tasks`, `daymark_get_task`, `daymark_list_projects`, `daymark_get_project`, `daymark_list_project_milestones`) using server-propagated authenticated owner context (`tools/context.py`), strict argument schemas, bounded agent page sizes (max 25), and existing read-only/approval/timeout boundaries.
- No live DAYMARK verification or browser manual walkthrough was performed; automated tests use mocked upstream responses. DAYMARK write operations, sync/polling/webhooks, and distributed caching remain out of scope.

**Next:** Phase 4 planning features using local/user-entered data (or JARVIS-side integrations), plus optional hardening (shared rate-limit/session backend for multi-worker deployments, password recovery workflow, operator audit tooling). See [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md) and ADR-024 in [DECISIONS.md](DECISIONS.md).
