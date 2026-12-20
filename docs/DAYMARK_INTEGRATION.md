# DAYMARK Integration Plan

## 1. Boundary

DAYMARK owns its productivity records and business rules. JARVIS is a separate application and repository. JARVIS communicates with DAYMARK over authenticated HTTP APIs only.

**Never connect JARVIS directly to DAYMARK's PostgreSQL database.** Direct database access would couple schemas, bypass authorization/business rules, and create a serious tenant-isolation risk.

## 2. Discovery required before coding

Inspect the actual DAYMARK repository and record:
- Authentication implementation and session/token lifecycle.
- User/account model and whether multi-user ownership is enforced.
- API route list and versioning.
- Task, project, milestone, tag, and status schemas.
- Pagination, filtering, error conventions, and rate limits.
- CORS and deployment topology.
- Existing audit/event mechanisms.
- Tests proving user A cannot access user B's records.

Do not assume any of these are complete. If authentication is absent or incomplete, treat secure multi-user integration as a prerequisite, not something JARVIS can work around.

## 3. Integration authentication

Preferred approaches, in order of feasibility:
1. A documented OAuth/OIDC-style authorization flow with user-scoped access and refresh tokens.
2. A dedicated signed integration token with narrow scopes and revocation.
3. A server-to-server integration credential only when DAYMARK can securely bind each request to the correct user.

Never use one global DAYMARK credential to fetch all users' records and rely on JARVIS to filter them afterward.

## 4. Initial capability matrix

| Capability | Initial access | Later access |
|---|---|---|
| List current user's tasks | Read | Read |
| Read task details | Read | Read |
| List current user's projects | Read | Read |
| Read project milestones | Read | Read |
| Summarize project status | Derived read | Derived read |
| Create task | Not in read-only phase | Approved write |
| Update task | Not in read-only phase | Approved write |
| Complete task | Not in read-only phase | Approved write |
| Reschedule task | Not in read-only phase | Approved write, if API supports it |
| Delete records | Excluded initially | Consider only with strong confirmation |

These are desired capabilities, not claims that the endpoints currently exist.

## 5. JARVIS tool design

Potential tool names:
- `daymark_list_my_tasks`
- `daymark_get_task`
- `daymark_list_my_projects`
- `daymark_get_project`
- `daymark_list_project_milestones`
- `daymark_create_task` (later, approval-gated)
- `daymark_update_task` (later, approval-gated)
- `daymark_complete_task` (later, approval-gated)

Tool implementation must:
- Derive identity from the authenticated JARVIS session.
- Use the user's linked DAYMARK credential.
- Validate identifiers and payloads.
- Handle pagination, timeouts, rate limits, and expired credentials.
- Return normalized, minimal data.
- Log execution without logging secrets.
- Never invent a successful response when DAYMARK fails.

## 6. User experience

- User explicitly connects DAYMARK.
- Explain requested permissions.
- Show connected account and connection health.
- Allow disconnect and credential revocation.
- Display when information was last fetched.
- Show proposed writes and require approval.
- Show confirmed result or a clear failure.

## 7. Acceptance tests

- User A cannot access User B's DAYMARK tasks via JARVIS.
- Disconnecting DAYMARK prevents further calls.
- Expired credentials fail safely and offer reconnection.
- Missing endpoints are reported as unsupported, not mocked.
- DAYMARK validation errors are surfaced accurately.
- Write operations are impossible in read-only mode.

---

## Phase 3.2 contract verification addendum (2026-12-20)

This addendum records the read-only source inspection of `D:\daymark` (HEAD `58a118b`, working tree containing pre-existing uncommitted learning/schedule/docs changes). Detailed evidence and file/line references are in [DAYMARK_DISCOVERY_REPORT.md](DAYMARK_DISCOVERY_REPORT.md) §8. Original contract §§1–7 above remain unchanged as the target.

### Verified status: BLOCKED

DAYMARK is explicitly a **single-user, no-authentication v1** application (`D:\daymark\docs\DECISIONS.md` ADR-004 and ADR-006; `docs/ARCHITECTURE.md` lines 3–5: “There is no authentication in v1: every endpoint operates on one implicit workspace”). Source inspection confirmed:

- **Authentication/identity:** No auth middleware, dependency, login/session, JWT, OAuth, API key, or token code exists. All routers depend only on `get_db` (`D:\daymark\backend\app\api\routers\*.py`). No user/account model or user-identity resolution exists.
- **Ownership/tenant isolation:** No `user_id`/owner/tenant fields exist on Task, Project, ProjectMilestone, Tag, TaskTag, ScheduleBlock, or Learning models. Task/project/milestone services query by ID or global filters without owner predicates. Milestone “ownership” is only project↔milestone membership (`_get_milestone` in `backend/app/services/projects.py`), not user isolation.
- **External credentials:** No credential issuance, hashing/storage, scopes, expiry, refresh, rotation, revocation, or disconnect endpoint exists. JARVIS cannot authenticate as a user.
- **Authentication tests:** None exist; `backend/tests/conftest.py` `ApiClient` sends unauthenticated requests and only overrides `get_db`. No cross-user isolation tests exist.
- **TLS/CORS/rate limits:** No rate limiting; no CORS middleware/configuration; no TLS configuration in the app or Compose (Compose currently runs PostgreSQL only). Local development is HTTP on `127.0.0.1:8000` with same-origin Vite proxy; frontend `lib/api.ts` sends no Authorization/credentials.

### Verified existing read endpoints (NOT safe for external use while unauthenticated)

All are implemented, have **no auth**, and are **global/unscoped**; response/error conventions are stable and reusable after securing.

| Capability | Method/path | Arguments | Response | Errors | Ownership |
|---|---|---|---|---|---|
| List tasks | `GET /api/v1/tasks` | `page` (≥1, def 1), `page_size` (1–100, def 25), `search`, `status` (`todo\|in_progress\|done`), `priority` (`low\|medium\|high`), `project_id` UUID, `sort_by` (`created_at\|updated_at\|due_date\|priority\|status\|title`), `sort_order` (`asc\|desc`) | `{items: TaskRead[], total, page, page_size}` | 422 envelope | None |
| Get task | `GET /api/v1/tasks/{task_id}` | UUID path | `TaskRead` | 404 `details.task_id`, 422 | None |
| List projects | `GET /api/v1/projects` | `page`, `page_size`, `search`, `status` (`planning\|active\|shipped`), `sort_by` (`created_at\|updated_at\|title\|status\|deadline`), `sort_order` | `{items: ProjectRead[], total, page, page_size}` | 422 envelope | None |
| Get project | `GET /api/v1/projects/{project_id}` | UUID path | `ProjectRead` (includes `milestones` and computed `milestones_total`, `milestones_completed`, `progress_percent`) | 404 `details.project_id`, 422 | None |
| List milestones | `GET /api/v1/projects/{project_id}/milestones` | UUID path | `{project_id, items: ProjectMilestoneRead[], total}` (ordered `position, created_at, id`; unpaginated) | 404 `details.project_id`, 422 | Project membership only |

Task fields: `id`, `title` (1–200), `description` (≤2000 nullable), `status`, `priority`, `due_date`, `due_time`, `project_id`, `created_at`, `updated_at`.
Project fields: `id`, `title` (1–200), `description`, `status`, `repo_url`, `tech_stack`, `deadline`, `milestones`, `created_at`, `updated_at`, computed progress fields.
Milestone fields: `id`, `project_id`, `title` (1–200), `is_completed`, `position` (≥0), `created_at`, `updated_at`.

Write routes (`POST`/`PATCH`/`DELETE`) exist on the same unauthenticated routers, including task/project/milestone mutations. A read-only integration cannot rely on client behavior; DAYMARK must enforce read-only scope server-side.

### Pagination, errors, rate limits

- Tasks/projects: page 1-based, page_size default 25 max 100, SQL `offset/limit`, deterministic `id ASC` tie-breaker, search uses escaped literal LIKE, filters/sort allowlists.
- Milestones: unpaginated list.
- Errors: `{"error":{"code","message","details"}}`; validation errors normalized to 422 `validation_error` (`backend/app/core/errors.py`).
- Rate limits: none implemented; no per-user/per-token quotas.

### Recommended integration architecture and credential lifecycle (after DAYMARK changes)

Preferred in order, consistent with §3 and least privilege:

1. **OAuth 2.0 authorization-code flow with PKCE and a read-only scope** if DAYMARK adds multi-user/hosted accounts; user consents, JARVIS receives short-lived user-scoped access token + revocable refresh token, and only read scope is granted.
2. **Dedicated scoped read-only integration/personal access token** bound to a specific user if OAuth is too heavy for local self-hosted DAYMARK. Token should be high-entropy, shown once, stored hashed by DAYMARK, carry an explicit user ID + read-only scope + expiry, and support rotation/revocation.
3. Do **not** use the browser session cookie/token for external JARVIS access, and never use a single global token for multiple users.

Required lifecycle: explicit user connect/consent; server-side token storage only (JARVIS encrypts at rest; never in frontend, logs, URLs, or error details); short-lived access where supported; refresh/rotation; immediate revocation on disconnect with JARVIS deleting/invalidating stored credentials; expired/revoked credentials fail safely and prompt reconnection; every request derives user identity from the credential server-side and never accepts a client-supplied user ID.

### Required DAYMARK changes before JARVIS connector

1. Authentication and user/account model with server-side identity resolution.
2. Ownership columns/foreign keys on tasks, projects, milestones (and other domains if exposed) and ownership predicates in every query/service; return 404/403 consistently for cross-user access.
3. External-client credential issuance/revocation with read-only scope, expiry/rotation, and secure token storage; reject writes for read-only scopes server-side.
4. Cross-user authorization tests and tests for expired/revoked tokens and scope enforcement.
5. Rate limiting for authenticated clients; documented 429/error behavior.
6. Published external API contract (base URL/versioning, read endpoints, fields, pagination, error/401/403/429 semantics) and TLS/deployment guidance for non-local connections.
7. CORS policy only if a browser client talks directly to DAYMARK; server-to-server JARVIS calls do not require browser CORS, but TLS is required off-loopback.

### Implementation decision

**BLOCKED.** Existing DAYMARK code does not provide a safe externally consumable read-only contract. JARVIS Phase 3 connector, credential flow, and DAYMARK agent tools remain unimplemented and honestly marked not connected (status endpoint in Phase 3.1). Re-run contract verification after DAYMARK implements the prerequisites above before starting the connector.

---

## Phase 3.3 connector foundation addendum (2026-12-20)

This addendum records the DAYMARK connector foundation implemented against the DAYMARK Phase 3.4 read-only integration API. It supersedes the Phase 3.2 "BLOCKED" implementation decision above (which is preserved as historical context); original §§1–7 remain unchanged.

### 1. Authoritative DAYMARK contract used

- **Credential format:** `dmi_<43 URL-safe base64 characters>`, generated by DAYMARK from 32 cryptographically random bytes (256 bits of entropy). DAYMARK stores only a SHA-256 digest and returns the raw credential once at creation.
- **Authentication:** `Authorization: Bearer dmi_...` only. Browser session cookies are a separate DAYMARK mechanism and are never used by JARVIS.
- **Scope:** `daymark:read` only. No write scope exists in this phase.
- **Base path:** `/api/v1/integrations/external/`.
- **Endpoints available for the next retrieval phase:** `GET /tasks`, `GET /tasks/{task_id}`, `GET /projects`, `GET /projects/{project_id}`, `GET /projects/{project_id}/milestones`, `GET /projects/{project_id}/milestones/{milestone_id}`. Task filters: `page`, `page_size`, `search`, `status`, `priority`, `project_id`, `sort_by`, `sort_order`. Project filters: `page`, `page_size`, `search`, `status`, `sort_by`, `sort_order`. Pagination defaults: page 1, page_size 25, maximum page_size 100.
- **Error statuses:** 401 invalid/expired/revoked/malformed credential; 403 insufficient scope or disabled account; 404 inaccessible/absent resource; 405 unsupported method; 422 invalid parameters; 429 rate limited (possibly with `Retry-After`).
- **Tenant identity:** DAYMARK derives the tenant solely from the credential. JARVIS never sends a user ID to select or override the tenant.

JARVIS this phase uses only the documented read-only `GET /api/v1/integrations/external/projects?page=1&page_size=1` for connection validation. Task/project/milestone retrieval methods, response models, and agent tools are intentionally deferred to the next phase.

### 2. Connector architecture and service boundaries

| Module | Responsibility |
|---|---|
| `backend/app/integrations/credentials/crypto.py` | Isolated AES-256-GCM authenticated encryption/decryption (`CredentialCipher`) with versioned envelope and key parsing. |
| `backend/app/integrations/credentials/store.py` | Owner-scoped SQLAlchemy persistence (`CredentialStore`) for encrypted credential + non-secret validation metadata. |
| `backend/app/integrations/daymark/client.py` | Bounded, GET-only `DaymarkHttpClient`; base URL validation/normalization; status/error mapping; redirect refusal. |
| `backend/app/integrations/daymark/schemas.py` | Typed request/status schemas, credential-format validation, connection states. |
| `backend/app/integrations/daymark/service.py` | `DaymarkIntegrationService`: configure/replace, validate, disconnect, safe status derivation. |
| `backend/app/api/dependencies.py` | `require_owner_scope()` server-side owner-scope resolution boundary. |
| `backend/app/api/routes.py` | Connection-management HTTP endpoints. |
| `frontend/src/features/integrations/` | `DaymarkStatusCard` connection-management UI and typed API helper. |

Database: `integration_credentials` table created additively via the existing `Database.create_schema()` (`Base.metadata.create_all`) convention. Columns: UUID `id`, `owner_scope`, `provider` (`daymark`), `encrypted_credential`, `scopes`, validation status/error/retry metadata, `created_at`, `updated_at`, `last_validated_at`, `last_validation_attempt_at`. A unique constraint on `(owner_scope, provider)` enforces one credential per provider per owner. Existing tables/data are untouched. No Alembic migration framework exists in JARVIS yet; this additive table is safe for existing SQLite databases. The raw credential is never stored.

### 3. Credential encryption, configuration, and lifecycle

- **Algorithm:** AES-256-GCM (`cryptography` 46.0.3 `AESGCM`), authenticated encryption with additional data `jarvis:daymark:credential:v1`. Every encryption generates a fresh 96-bit nonce from OS randomness. Stored envelope: `v1.<base64url nonce>.<base64url ciphertext+tag>`. Decryption authenticates the tag and version; malformed, truncated, unsupported-version, wrong-key, or tampered records raise a safe error with no plaintext fallback.
- **Key configuration:** `JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY` is a base64url-encoded 32-byte key, server-side only. Missing, whitespace, malformed, or wrong-length keys fail closed: configuring returns HTTP 503 `integration_configuration_error`, nothing is stored, and a previously configured credential reports status `error` with `last_error_category: "configuration_error"` until the key is fixed. The key is never logged, returned, or placed in frontend bundles. `Settings` hides it from `repr`.
- **Key generation (local):** `python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"`. Put the value only in the git-ignored `.env` (see `.env.example`).
- **Backup:** Back up the key separately from the SQLite database using an approved secret store. Losing the key makes the stored credential undecryptable; the user must replace the credential from DAYMARK.
- **Rotation:** There is no automatic re-encryption routine yet. To rotate, replace the key in configuration and re-enter the credential via the UI/API (or disconnect first); the old ciphertext cannot be decrypted with the new key. Keep the old key until the replacement succeeds if preserving rollback is desired.
- **Base URL:** `JARVIS_DAYMARK_API_BASE_URL`; validated and normalized (trailing slash removed, default port dropped, userinfo/query/fragment rejected). `JARVIS_ENV=production` requires HTTPS. Non-production HTTP is accepted only for loopback hosts (`localhost`, `127.0.0.1`, `::1`).
- **Lifecycle:** saving/replacing stores the encrypted credential and resets validation metadata (`configured`, never `connected`); validation performs the real GET and updates metadata; disconnect deletes the row immediately and is idempotent. The raw credential is never returned by status/validation/error responses. Replacing a credential resets prior validation results so stale `connected` state is not reported.

### 4. JARVIS API endpoints

All endpoints are under `/api/v1/integrations/daymark/` and use the standard `{"error":{"code","message","details"}}` envelope on errors.

| Method | Endpoint | Behavior |
|---|---|---|
| `GET` | `/status` | Safe non-secret `DaymarkIntegrationStatus`: state, `connected`, `credential_configured`, `credential_storage_ready`, `contract_verified`, `read_only`, capabilities, timestamps, safe error category, `retry_after_seconds`, message. |
| `PUT` | `/credentials` | Body `{"credential":"dmi_<placeholder>"}`. Validates token format, encrypts, stores/replaces for the server-resolved owner. Returns status (`configured`, `connected: false`). Extra owner fields rejected (422). |
| `POST` | `/validate` | Uses the stored credential to call DAYMARK; returns updated status. `409 integration_not_configured` if none; `503 integration_configuration_error` if encryption config invalid. |
| `DELETE` | `/credentials` | Deletes locally stored credential; `204`; repeated calls remain `204`. |

Supported connection states: `not_configured`, `configured`, `connected`, `invalid_credentials`, `insufficient_scope`, `account_disabled`, `unavailable`, `error`. Only a validated 200 response with a conforming pagination envelope (`items` list of objects, non-negative integer `total`, positive integer `page`/`page_size`, `len(items) <= page_size`) yields `connected`.

**Error mapping (safe, no upstream body or headers returned):**

| Condition | State / category |
|---|---|
| DAYMARK 401 | `invalid_credentials` / `invalid_credentials` |
| DAYMARK 403 with `error.code == "account_disabled"` | `account_disabled` / `account_disabled` |
| DAYMARK 403 otherwise | `insufficient_scope` / `insufficient_scope` |
| DAYMARK 404 / 405 / 422 | `error` / `not_found` / `method_not_allowed` / `invalid_request` |
| DAYMARK 429 | `unavailable` / `rate_limited`; numeric `Retry-After` preserved (clamped to 86400s) |
| DAYMARK 5xx | `unavailable` / `remote_server_error` |
| Network error / timeout | `unavailable` / `network_unavailable` or `timeout` |
| Redirect (3xx) | `error` / `unexpected_redirect` (never followed) |
| Invalid JSON / contract shape | `error` / `invalid_response` |
| Other status | `error` / `unexpected_status` |
| Stored ciphertext unreadable | `error` / `credential_unreadable` |
| Missing/invalid encryption key | Status `error` / `configuration_error` when a credential exists; save/validate HTTP 503 `integration_configuration_error` |
| Invalid/missing base URL | Validation HTTP 503 `integration_configuration_error` (no remote request is made; saving does not use the base URL) |

Validation failures do not clear the historical `last_validated_at` timestamp, but `connected` is false whenever the latest validation is not `connected`. No automatic retries occur for authentication, validation, or transport failures. `last_validation_attempt_at` records every attempt; `last_validated_at` records only successful validations.

**Example requests (placeholders only — never use real credentials in docs or logs):**

```powershell
# Save a credential (the value is a placeholder, not a real token)
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8001/api/v1/integrations/daymark/credentials `
  -ContentType "application/json" `
  -Body '{"credential":"dmi_<placeholder>"}'

# Check status and validate
Invoke-RestMethod http://127.0.0.1:8001/api/v1/integrations/daymark/status
Invoke-RestMethod -Method Post http://127.0.0.1:8001/api/v1/integrations/daymark/validate

# Disconnect
Invoke-RestMethod -Method Delete http://127.0.0.1:8001/api/v1/integrations/daymark/credentials
```

```text
# What JARVIS sends to DAYMARK during validation (server-side only):
GET {JARVIS_DAYMARK_API_BASE_URL}/api/v1/integrations/external/projects?page=1&page_size=1
Authorization: Bearer dmi_<placeholder>
Accept: application/json
```

### 5. Frontend connection management

`DaymarkStatusCard` in the sidebar preserves the existing JARVIS visual style and supports:

- **Not configured:** explains read-only behavior, masked (`type="password"`) credential input with `autocomplete="off"`, Connect button, missing-encryption-config warning, and input clearing after successful submission.
- **Configured / connected / error:** status label, actionable safe error message, validation attempt/time metadata, last successful validation time, supported read-only capabilities (`tasks:read`, `projects:read`, `milestones:read`), Validate connection, Replace credential (masked form), and Disconnect with inline confirmation.
- **Pending/success/failure:** disabled buttons and "Saving…"/"Validating…"/"Disconnecting…" labels; success feedback; error messages mapped from safe codes without showing raw backend/upstream details.

Secret safeguards: the raw credential exists only transiently in the password input/component state during form submission, is cleared after success, is never written to `localStorage`/`sessionStorage`/cookies/URLs/console, is never returned by status APIs, and no query-cache library is used. Error messages never include the submitted token. There is no invented link to a DAYMARK UI URL in the frontend.

### 6. Security limitations and blockers

- **JARVIS authentication blocker (multi-user):** JARVIS currently has no user accounts, login/session system, session cookies, or CSRF protection. Its existing ownership model is the implicit local single-user workspace (`LOCAL_OWNER_SCOPE = "local"`). This phase did **not** introduce a parallel/fake identity mechanism. `require_owner_scope()` centralizes server-side resolution to that existing local scope and rejects/ignores client-supplied owner fields/headers/query parameters; service-layer tests prove owner-scope isolation between arbitrary scopes. Therefore "authenticated JARVIS user" and per-user multi-user credential ownership remain **unimplemented/blocked** until JARVIS adds real authentication and CSRF protection; the API must stay on the default loopback binding and must not be exposed to untrusted networks. Treat this as the exact blocker rather than a completed prerequisite.
- **CSRF:** no existing CSRF mechanism applies because no browser session auth exists; no new CSRF protection was invented. Mutating endpoints rely on the local same-origin/CORS-allowlist boundary; this is not sufficient for remote multi-user deployment.
- **No write/retrieval scope:** only `daymark:read` and validation GET exist; task/project/milestone retrieval, agent tools, writes, background sync, caching, and retries are deliberately out of scope.
- **403 classification:** the contract states 403 covers both insufficient scope and disabled account but does not mandate a body schema. JARVIS maps a recognizable `{"error":{"code":"account_disabled"}}` to `account_disabled` and treats other 403 responses as `insufficient_scope`; this is a safe conservative classification, not a guarantee of upstream detail.
- **In-process metadata:** validation results and credential row are stored in SQLite; no audit event table or credential rotation endpoint exists in this phase.
- **No real DAYMARK validation was run** in this environment; tests use `httpx.MockTransport` with synthetic placeholder tokens only. A live validation requires a real DAYMARK instance and user-created credential.
- **Dependency:** `cryptography==46.0.3` (with transitive `cffi`, `pycparser`) was added because the Python standard library provides no maintained AEAD/AES-GCM implementation; see ADR-019 in `DECISIONS.md`.


---

## Phase 3.4 authenticated owner-scope addendum (2026-12-20)

This addendum supersedes the Phase 3.3 "JARVIS authentication blocker" statements above (which are preserved as historical context).

### 1. Authenticated owner identity replaces the temporary local scope

- `require_owner_scope()` in `backend/app/api/dependencies.py` no longer returns a fixed `"local"` value. It resolves the authenticated JARVIS user exclusively from the validated server-side `jarvis_session` cookie and returns `AuthContext.user.id`.
- DAYMARK status (`GET`), credential configure/replace (`PUT`), validation (`POST`), and disconnect (`DELETE`) all use that authenticated user ID as `owner_scope`. Owner identity is never read from request bodies, query parameters, or headers; forged `owner_scope`/`user_id` fields and headers are rejected or ignored.
- All DAYMARK mutations require a valid session plus the session-bound `X-CSRF-Token` header and trusted origin; failures return 401 or 403 `csrf_failed`. Status GET requires only a valid session.
- `CredentialStore` remains owner-scoped and AES-256-GCM envelope handling is unchanged. Raw credentials and ciphertext are never returned.
- API-level tests create two independent JARVIS users and verify User B cannot read, validate, replace, or delete User A's credential; replacing/disconnecting B does not affect A; each user's validation sends only their own bearer token.

### 2. Legacy `owner_scope = 'local'` credential handling

Existing `integration_credentials` rows with `owner_scope = 'local'` (created by the Phase 3.3 temporary local scope) are preserved byte-for-byte. During the **first-owner bootstrap**, `POST /api/v1/auth/setup` atomically reassigns these unambiguous pre-auth `local` rows (credentials, conversations, messages, tool executions) to the newly created owner's UUID in the same transaction as account creation; ciphertext and metadata remain unchanged and decryptable with the same `JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY`. Re-running the migration helper is an idempotent no-op. If an owner account already exists while `local` rows remain (or if ownership is ambiguous), those rows are **not** silently assigned or deleted: they remain hidden (status reports `not_configured`) until an operator, after back-up and inspection, explicitly updates the `owner_scope` to the verified target user UUID:

```sql
-- Back up the SQLite database first. Inspect before changing anything.
SELECT id, owner_scope, provider, created_at FROM integration_credentials
 WHERE owner_scope = 'local';
UPDATE integration_credentials SET owner_scope = '<verified-user-uuid>'
 WHERE owner_scope = 'local' AND provider = 'daymark';
```

The encrypted credential remains decryptable with the same `JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY`. Legacy `conversations`/`messages`/`tool_executions` rows with `owner_scope = 'local'` are handled the same way (see README authentication/migration note).

### 3. Current boundaries

- DAYMARK connection validation still uses only `GET /api/v1/integrations/external/projects?page=1&page_size=1`; no task/project/milestone retrieval endpoints, write operations, or agent tools were added in this phase.
- Existing DAYMARK error mapping, encryption key fail-closed behaviour, and frontend connection-management UX are preserved. Authentication 401 responses from JARVIS trigger the frontend auth-expiry redirect; DAYMARK upstream 401s remain mapped to the integration status `invalid_credentials`.
- The Phase 3.3 addendum's "JARVIS authentication blocker" and "CSRF not applicable" statements no longer describe the current implementation; authentication, sessions, and CSRF protection now exist as documented in [ARCHITECTURE.md](ARCHITECTURE.md) and README.

---

## Phase 3.5 read-only data retrieval addendum (2026-12-20)

This addendum supersedes the Phase 3.3/3.4 "retrieval deferred / no task-project-milestone retrieval" statements above (kept as historical context).

### 1. Verified upstream contract used

The contract below was taken from the existing JARVIS DAYMARK documentation and discovery report (`docs/DAYMARK_DISCOVERY_REPORT.md` §§5–6 and the Phase 3.3 addendum). It was **not** re-verified against a live DAYMARK server in this environment; automated tests use mocked `httpx.MockTransport` responses, and a live smoke test remains a manual step.

- **Base path:** `/api/v1/integrations/external/`; credentials are sent only as `Authorization: Bearer dmi_...`; tenant identity comes solely from the credential. JARVIS never sends a user/owner ID upstream.
- **GET endpoints (GET-only; no write route or tool exists):**

| Capability | Upstream endpoint | Query parameters | Response shape |
|---|---|---|---|
| List tasks | `GET .../tasks` | `page` (≥1, default 1), `page_size` (1–100, default 25), `search`, `status` (`todo\|in_progress\|done`), `priority` (`low\|medium\|high`), `project_id` (UUID), `sort_by` (`created_at\|updated_at\|due_date\|priority\|status\|title`), `sort_order` (`asc\|desc`) | `{items: TaskRead[], total, page, page_size}` |
| Get task | `GET .../tasks/{task_id}` | UUID path | `TaskRead` |
| List projects | `GET .../projects` | `page`, `page_size`, `search`, `status` (`planning\|active\|shipped`), `sort_by` (`created_at\|updated_at\|title\|status\|deadline`), `sort_order` | `{items: ProjectRead[], total, page, page_size}` |
| Get project | `GET .../projects/{project_id}` | UUID path | `ProjectRead` |
| List project milestones | `GET .../projects/{project_id}/milestones` | UUID path; unpaginated | `{project_id, items: ProjectMilestoneRead[], total}` |
| Get project milestone | `GET .../projects/{project_id}/milestones/{milestone_id}` | UUID path | `ProjectMilestoneRead` |

- **`TaskRead` fields:** `id` UUID, `title` (1–200), `description` (nullable), `status`, `priority`, `due_date` (`date|null`), `due_time` (`time|null`), `project_id` (`UUID|null`), `created_at`, `updated_at`.
- **`ProjectRead` fields:** `id`, `title`, `description` (nullable), `status`, `repo_url` (nullable), `tech_stack` (list of strings), `deadline` (`date|null`), `milestones` (list of `ProjectMilestoneRead`), `created_at`, `updated_at`, computed `milestones_total`, `milestones_completed`, `progress_percent` (0–100).
- **`ProjectMilestoneRead` fields:** `id`, `project_id`, `title`, `is_completed` (bool), `position` (≥0), `created_at`, `updated_at`.
- **Error statuses:** 401 invalid/expired/revoked/malformed credential; 403 insufficient scope or disabled account (`{"error":{"code":"account_disabled"}}` recognized, other 403 treated as insufficient scope); 404 absent/inaccessible resource; 405 unsupported method; 422 invalid parameters; 429 rate limited (numeric `Retry-After` preserved, clamped to 86400s); 5xx upstream failure. 3xx redirects are never followed.
- **JARVIS validation:** upstream 200 payloads must be JSON objects; Pydantic schemas reject missing/invalid required fields, wrong types, invalid status/priority/date values, `progress_percent` outside 0–100, list length exceeding `page_size`, `total < len(items)`, non-100 responses larger than 1,000,000 bytes, and paginated responses whose `page`/`page_size` do not echo the request. Unknown extra upstream fields are ignored (forward-compatible). Milestone list `project_id` must match the requested project; milestone detail `id`/`project_id` must match the path.

### 2. JARVIS read-only API

All routes require an authenticated JARVIS session (`require_owner_scope()` → authenticated user ID) and are GET-only; the stored credential is looked up and decrypted server-side for that owner. No owner/credential ID is accepted from clients. Errors use the standard `{"error":{"code","message","details"}}` envelope.

| Method | JARVIS endpoint | Behavior |
|---|---|---|
| GET | `/api/v1/integrations/daymark/tasks` | Paginated task list; same query parameters as upstream. Returns `{items, total, page, page_size}`. |
| GET | `/api/v1/integrations/daymark/tasks/{task_id}` | Task detail; UUID path validation. |
| GET | `/api/v1/integrations/daymark/projects` | Paginated project list; documented filters/sorting. |
| GET | `/api/v1/integrations/daymark/projects/{project_id}` | Project detail including milestones and computed progress. |
| GET | `/api/v1/integrations/daymark/projects/{project_id}/milestones` | `{project_id, items, total}`. |
| GET | `/api/v1/integrations/daymark/projects/{project_id}/milestones/{milestone_id}` | Milestone detail. |

**Pagination:** JARVIS defaults to `page=1`, `page_size=25`, enforces `page >= 1` and `1 <= page_size <= 100` before any upstream call, forwards the exact values, and returns upstream pagination metadata. Milestone lists are unpaginated as documented. No endpoint performs client-side filtering as a substitute for upstream filters, and none fetches all pages automatically.

**JARVIS error mapping (safe messages only; upstream bodies/headers/tokens are never returned):**

| Condition | HTTP status | Error code | Details / headers |
|---|---|---|---|
| No stored credential | 409 | `integration_not_configured` | none |
| Missing/invalid encryption key or unreadable ciphertext | 503 | `integration_configuration_error` | none |
| Upstream 401 | 403 | `daymark_credential_rejected` | none (JARVIS 401 remains reserved for session expiry) |
| Upstream 403 (not disabled account) | 403 | `daymark_insufficient_scope` | none |
| Upstream 403 with `error.code == "account_disabled"` | 403 | `daymark_account_disabled` | none |
| Upstream 404 | 404 | `daymark_not_found` | none (no existence leak) |
| Upstream 429 | 429 | `daymark_rate_limited` | `details.retry_after_seconds`, `Retry-After` when numeric upstream value present |
| Upstream network error / timeout / 5xx | 503 | `daymark_unavailable` | `details.reason` = `network_unavailable` / `timeout` / `remote_server_error` |
| Invalid JSON, wrong shape, oversized body | 502 | `daymark_invalid_response` | none |
| Upstream 3xx/405/422/other status | 502 | `daymark_unexpected_response` | `details.reason` safe category (`unexpected_redirect`, `method_not_allowed`, `invalid_request`, etc.) |
| Invalid JARVIS query/path parameters | 422 | `validation_error` | standard FastAPI validation envelope |

No automatic retries are performed for any retrieval error. Upstream 401/403 auth failures update stored validation metadata (status `invalid_credentials`, `insufficient_scope`, or `account_disabled`) so the status endpoint reflects the rejected credential; transient/unavailable failures do not erase a prior successful validation timestamp. Transport uses the existing shared client: bounded timeouts, TLS verification enabled, redirects refused, bearer token only in the `Authorization` header, response size cap of 1,000,000 bytes, and paths restricted to `/api/v1/integrations/external/` (no query/fragment in the path argument).

### 3. Agent tools (read-only)

When the application builds its default registry, the DAYMARK service registers five tools. Each is `read_only`, requires no approval, has `timeout_seconds=15` (within the bounded runtime/executor limits), and uses Pydantic `extra="forbid"` inputs:

| Tool | Arguments | Result |
|---|---|---|
| `daymark_list_tasks` | `page` (1–10000, default 1), `page_size` (1–25, default 10), optional `search` (≤200), `status`, `priority`, `project_id` UUID, `sort_by`, `sort_order` | `{page, page_size, total, items[]}` concise task summaries (description truncated to 500 chars for lists) |
| `daymark_get_task` | `task_id` UUID | Full task fields |
| `daymark_list_projects` | `page`, `page_size` (1–25), optional `search`, `status`, `sort_by`, `sort_order` | `{page, page_size, total, items[]}` project summaries without nested milestones |
| `daymark_get_project` | `project_id` UUID | Project fields including milestones and progress |
| `daymark_list_project_milestones` | `project_id` UUID | `{project_id, total, items[]}` |

**Owner and security boundaries:** the owner scope is propagated from `ChatService` → `AgentRuntime` → `ToolExecutor` through a server-side `ContextVar` (`tools/context.py`) for the duration of each tool call; it is never a model-supplied argument. Calling a DAYMARK tool without an authenticated owner context fails safely. Model-supplied owner/user/credential fields are rejected by `extra="forbid"`; there are no URL, header, token parameters and no create/update/complete/delete/modify tools. Upstream failures become safe `ToolExecutionError` messages without credentials, raw bodies, or stack traces. Tool arguments cannot exceed the page bounds above. Existing read-only tools and approval boundaries are unchanged.

### 4. Frontend data browser and cache isolation

`DaymarkStatusCard` shows **Browse DAYMARK data** (only when connected) which opens `DaymarkDataPanel` (accessible modal dialog with `role="dialog"`, `aria-modal`, Escape/close/backdrop close, tab roles). Tasks tab: paginated list (`page_size=10`), loading/empty/error states, expandable task detail fetched from the detail endpoint. Projects tab: paginated list, selecting a project loads project detail and milestone list concurrently, and milestones expand via the milestone detail endpoint. Error states map safe JARVIS error codes (disconnected integration, rejected/expired credential, scope, disabled account, rate limit with retry time, unavailable, invalid response, configuration) to actionable messages; no raw backend errors or tokens are shown.

Data is held only in component state (no `localStorage`/`sessionStorage`, no persistence). Closing the panel unmounts it; logout unmounts the authenticated shell; `AuthenticatedApp` is keyed by the authenticated user ID so account changes reset all browser state. No backend caching layer or distributed cache was added.

### 5. Known limitations

- No live DAYMARK retrieval request was executed in this environment; automated tests use mocked upstream responses. Response fields are validated strictly against the documented schemas above; if a live DAYMARK version adds new required fields or changes envelopes, requests fail closed with `daymark_invalid_response` rather than guessing.
- Milestone lists follow the documented unpaginated contract; no synthetic client pagination is applied.
- No write operation, background sync, polling, webhook, caching layer, or retry loop exists.
- Rate limiting/RBAC and authentication limitations from Phase 3.4 remain unchanged.
