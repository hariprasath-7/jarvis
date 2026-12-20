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

## Phase 3.2 DAYMARK contract verification (2026-12-20)

### ADR-018 — DAYMARK read-only integration remains blocked; require authenticated user-scoped read-only external credentials

**Status:** Proposed/pending DAYMARK-side implementation; no connector or credential flow implemented.

**Context:** Read-only inspection of the DAYMARK working tree (HEAD `58a118b`, with pre-existing uncommitted changes) confirmed no authentication, no user/account model, no per-user ownership or tenant isolation, no external token/OAuth flow, no revocation, no rate limiting, no CORS middleware, and no TLS configuration. DAYMARK's own `docs/DECISIONS.md` ADR-004 records “No authentication in v1… No login, no user table, no tokens.” Existing tasks/projects/milestones read endpoints are unauthenticated and operate on one global workspace; evidence is in [DAYMARK_DISCOVERY_REPORT.md](DAYMARK_DISCOVERY_REPORT.md) §8.

**Decision:** Keep JARVIS Phase 3 read-only connector, credential storage/flow, and DAYMARK agent tools blocked. When DAYMARK is ready, accept only a user-scoped, server-side read-only external credential model: prefer OAuth 2.0 authorization-code + PKCE with read-only scope for multi-user/hosted deployments, or a dedicated scoped read-only integration token bound to one user with secure hashing, expiry/rotation, and revocation for local self-hosted deployments. Do not use browser session credentials, a global shared credential, or direct database access. JARVIS must store credentials encrypted server-side, expose no secrets to frontend/logs, enforce disconnect/revocation, and test cross-user/expired/revoked/write-denied cases.

**Consequence:** JARVIS remains useful without DAYMARK; the Phase 3.1 status endpoint continues to report `blocked`/not connected. Re-verify DAYMARK's contract before any connector implementation. Existing endpoint shapes (`/api/v1/tasks`, `/api/v1/projects`, project milestones, pagination/error envelope) can be reused only after DAYMARK secures and user-scopes them.

## Phase 3.3 connector foundation (2026-12-20)

### ADR-019 — Use `cryptography` AES-256-GCM for server-side credential encryption

**Status:** Accepted for Phase 3.3 (local connector foundation).

**Decision:** Add the maintained `cryptography==46.0.3` package (PyPI; Python Cryptographic Authority; Apache-2.0 OR BSD-3-Clause; pulled transitive dependencies `cffi==2.1.1` and `pycparser==3.12`) to the backend for authenticated encryption of integration credentials at rest. Store `v1.<base64url nonce>.<base64url ciphertext+tag>` with a fresh 96-bit nonce per encryption and `jarvis:daymark:credential:v1` as additional authenticated data. Key comes only from `JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY` (base64url-encoded 32 bytes); missing/invalid keys fail closed.

**Reason:** Python's standard library has no maintained AEAD/AES-GCM primitive. Hand-rolling authenticated encryption would be unsafe. `cryptography` is already the ecosystem-standard maintained implementation, compatible with Python 3.12+, and is isolated behind `CredentialCipher` so it can be swapped or reviewed independently. This dependency was required by the Phase 3.3 task, which explicitly permits adding a genuinely necessary dependency with justification.

**Consequence:** `backend/pyproject.toml` and `backend/uv.lock` now include `cryptography` (and transitive `cffi`, `pycparser`). Operators must configure and back up a key before saving DAYMARK credentials; key rotation currently requires re-entering the credential (no automatic re-encryption).

### ADR-020 — Bind DAYMARK credential management to the existing local owner scope; record multi-user auth blocker

**Status:** Accepted as a local single-user connector foundation; multi-user authentication remains blocked/pending.

**Context:** JARVIS has no user accounts, login/session system, CSRF protection, or per-user identity resolution. Existing conversations and tool executions use the implicit `LOCAL_OWNER_SCOPE = "local"` scope, and the default deployment binds to `127.0.0.1`.

**Decision:** Reuse the existing server-side owner-scope model rather than introduce a parallel/fake authentication mechanism. `require_owner_scope()` in `backend/app/api/dependencies.py` resolves `LOCAL_OWNER_SCOPE` for integration routes (never from client input); `CredentialStore` filters every read/write/delete by `owner_scope`; service-layer tests verify isolation between distinct owner scopes. Document clearly that the "authenticated JARVIS user", cross-user API isolation, and CSRF requirements are **not** satisfied for multi-user deployments until JARVIS gains real authentication/session/CSRF support. The connector management API must not be exposed beyond the trusted local boundary.

**Reason:** The Phase 3.3 task explicitly says not to introduce a parallel insecure identity mechanism and to stop/document the blocker for unsafe per-user ownership. Implementing the independent secure connector foundation against the existing local ownership boundary preserves current architecture and provides real value without falsely claiming authentication. A future authentication phase must replace `require_owner_scope()` with authenticated identity resolution and add CSRF protection before remote/multi-user use.

**Consequence:** `GET /api/v1/integrations/daymark/status`, `PUT/DELETE /api/v1/integrations/daymark/credentials`, and `POST /api/v1/integrations/daymark/validate` require no login in the current local single-user build (consistent with all existing JARVIS routes and documented loopback binding). Multi-user credential ownership remains an explicit outstanding blocker.


## Phase 3.4 authentication, sessions, and CSRF (2026-12-20)

### ADR-021 — Use `argon2-cffi` for Argon2id password hashing

**Status:** Accepted for Phase 3.4.

**Decision:** Add `argon2-cffi==25.1.0` (PyPI; MIT; transitive `argon2-cffi-bindings==26.2.0`, MIT) and hash account passwords with Argon2id via the maintained `PasswordHasher` (64 MiB memory, 3 passes, 4 lanes, 16-byte random salt, 32-byte hash). Verification is performed only by the maintained library; no custom password hashing is implemented.

**Reason:** The task prefers Argon2id using a maintained library, and the project had no password-hashing dependency. Argon2id is the current password-hashing recommendation and the library handles salts and constant-time verification. This is genuinely necessary to store passwords safely; no alternative maintained implementation was already present.

**Consequence:** `backend/pyproject.toml` and `backend/uv.lock` now include `argon2-cffi` and bindings. Password policy is minimum 12 / maximum 256 characters; no complexity rules beyond length/blank checks. Accounts with unknown emails perform a dummy verification to reduce timing differences.

### ADR-022 — Opaque server-side sessions, HttpOnly cookie, and session-bound CSRF header

**Status:** Accepted for Phase 3.4.

**Decision:**

- **Accounts:** minimal `users` table (id, normalized unique lowercase email, Argon2id hash, active flag, timestamps, last login). Initial account creation is atomic via conditional `INSERT ... WHERE NOT EXISTS` so concurrent first-run setup requests yield exactly one owner; there is no public registration endpoint afterward, no default account/password, and no startup account creation.
- **Sessions:** opaque 256-bit tokens (`secrets.token_urlsafe(32)`) sent only in the `jarvis_session` cookie. Only the SHA-256 token digest is stored (`user_sessions.token_hash`, unique). Session rows carry a per-session CSRF token (stored server-side so `/auth/me` can restore it without reissuing), `expires_at`, and `revoked_at`. Resolve rejects missing/invalid/expired/revoked sessions and disabled accounts. Refresh rotates both the session token digest and CSRF token and invalidates the old token immediately; logout sets `revoked_at` and clears the cookie.
- **Cookie:** `HttpOnly`, `SameSite=Lax`, `Path=/api`, no `Domain`, configurable lifetime (default 24h). `Secure` is always forced when `JARVIS_ENV=production`/`prod`; in development it is off by default and configurable for local HTTPS testing. Credentialed CORS uses explicit `JARVIS_CORS_ORIGINS`; wildcard origins are rejected.
- **CSRF:** synchronizer token bound to the session, returned by setup/login/`/auth/me`/refresh, required as `X-CSRF-Token` on all authenticated mutations and compared with `hmac.compare_digest`. Query-string tokens are never accepted. Login/setup/logout/refresh also validate browser `Origin`/`Referer`/`Sec-Fetch-Site` against configured and same origins.
- **Ownership:** `require_owner_scope()` now resolves the authenticated user's database ID; conversations, messages, tool traces, and DAYMARK credentials are all owner-scoped by that ID. Legacy rows with `owner_scope = 'local'` are preserved and hidden rather than auto-assigned.
- **Frontend:** React setup/login/authenticated/logout states; session restored through `/auth/me`; CSRF token kept only in memory; API clients send `credentials: "include"` and attach the CSRF header; 401 redirects to login.

**Reason:** Matches existing FastAPI/React/SQLAlchemy architecture without adding an identity framework; avoids token exposure to JavaScript; provides immediate server-side revocation/expiry and strong CSRF protection while preserving existing ownership columns.

**Consequence:** This resolves ADR-020's authentication blocker for local accounts. Remaining limitations: no OAuth/social login, email verification, email password reset, or RBAC/admin UI; operator recovery from a lost password is local trusted-database maintenance only; SQLite is a single-node store and multi-worker production deployment needs shared-appropriate session/rate-limit review. Phase 3.3 DAYMARK retrieval tools remain out of scope.

### ADR-023 — Deliberate bootstrap token, registration disabled, in-process rate limiting, and atomic legacy-scope migration

**Status:** Accepted for Phase 3.4 refinement.

**Decision:**

- **Bootstrap:** First-owner setup requires a server-configured `JARVIS_BOOTSTRAP_TOKEN` passed as `bootstrap_token` in `POST /api/v1/auth/setup` (Setup code field in the UI). Missing config fails closed (`503 bootstrap_not_configured`); mismatch returns `403 invalid_bootstrap_token` using `hmac.compare_digest`; correct token is single-use because setup is permanently disabled after the first account. The token is never logged or returned. No public registration endpoint exists.
- **Rate limiting:** `backend/app/rate_limit.py` implements a bounded, thread-safe, per-process sliding-window limiter keyed by scope + direct client IP (forwarded headers are not trusted). Login (default 5/60s) and setup (default 3/60s) return `429 rate_limited` with `Retry-After` and `error.details.retry_after_seconds`; successful login/setup resets the key. Limits are configurable via `JARVIS_AUTH_LOGIN_RATE_LIMIT`, `JARVIS_AUTH_SETUP_RATE_LIMIT`, and `JARVIS_AUTH_RATE_LIMIT_WINDOW_SECONDS`. For multi-worker/proxied deployments, add shared or reverse-proxy limiting; this is a documented limitation.
- **Legacy ownership migration:** Because pre-auth JARVIS had exactly one implicit local owner, rows with `owner_scope = 'local'` are unambiguous and are migrated atomically to the first authenticated owner inside `AuthService.create_initial_account()` (same transaction as conditional user insert, before session issuance/commit). Ciphertext and metadata are untouched. `AuthService.migrate_legacy_owner_scope(user_id)` is explicit and idempotent. If an owner already exists while `local` rows remain, or a migration step fails, the transaction rolls back/fails closed and operator reassignment remains documented rather than silently guessing.

**Reason:** Satisfies deliberate bootstrap without an open admin-registration endpoint, adds bounded login/setup abuse protection without new infrastructure, and resolves the kept Phase 3.3 credential without data loss or silent guessing.

**Consequence:** `.env.example`, README, docs, frontend setup screen (Setup code field), and tests updated. The rate limiter is not a distributed store; trusted reverse-proxy configuration and TLS remain deployment responsibilities.

### ADR-024 — Read-only DAYMARK retrieval through the existing client/service, with server-propagated tool owner context

**Status:** Accepted for Phase 3.5.

**Decision:**

- Extend the existing `DaymarkHttpClient` with one generic `get_json` method restricted to `/api/v1/integrations/external/` rather than adding a second HTTP stack; parse responses into strict typed Pydantic models in the existing daymark schemas/service and expose six GET-only authenticated routes under `/api/v1/integrations/daymark/`.
- Map upstream errors to distinct safe JARVIS error codes, deliberately avoiding HTTP 401 for upstream credential rejection (403/409/429/502/503 instead) so the frontend does not mistake a revoked DAYMARK credential for an expired JARVIS session.
- Keep `page_size <= 100` at the HTTP boundary and `<= 25` for agent tools; never fetch all pages automatically; never retry automatically.
- Expose five read-only agent tools through a `ContextVar`-based `ToolContext` carrying the server-resolved owner scope from `ChatService` through `AgentRuntime` and `ToolExecutor` for each invocation. Owner scope is never a tool argument; existing tool signatures, permission checks, approval boundaries, and timeouts are unchanged.
- Keep frontend retrieval data in component memory only; unmount the panel when closed or logged out and key the authenticated app by user ID.

**Reason:** Reuses Phase 3.3/3.4 credential encryption, ownership, HTTP client and auth boundaries; satisfies read-only retrieval and safe agent integration without introducing a write surface, new dependency, or weakened security architecture.

**Consequence:** Retrieval is tested against mocked upstream responses only; a live DAYMARK smoke test remains manual. Strict response validation means incompatible upstream schema changes fail closed rather than partially parsing.
