# JARVIS

**Free-first, local-first, open-source, self-hostable personal AI assistant and productivity platform.**

JARVIS is designed to help people plan their days, research topics, manage projects, learn, remember useful context, receive reminders, and safely execute approved actions. It works independently, or integrates with DAYMARK through authenticated APIs.

> **Status: Phase 3.5 — DAYMARK read-only data retrieval and read-only agent tools implemented.**
> The repository contains a working FastAPI backend, React/TypeScript chat interface, local Ollama streaming, persistent per-user conversations, an agent runtime with registered read-only tools (`calculator`, `current_datetime`, `text_analyzer`, plus five `daymark_*` retrieval tools), visible tool activity, execution traces, a first-run JARVIS account setup with Argon2id passwords, HttpOnly server-side sessions, session-bound CSRF protection, and a DAYMARK integration with encrypted server-side credential storage, real read-only connection validation, disconnect controls, read-only task/project/milestone APIs, and a DAYMARK data browser. No DAYMARK write operation exists. See [docs/DAYMARK_INTEGRATION.md](docs/DAYMARK_INTEGRATION.md) and [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md).

## Why JARVIS

- **User-owned and local-first.** Ollama-powered local inference is a first-class mode; no paid API or hosted account is required for the core experience.
- **No surprise costs or silent cloud switching.** Cloud providers are optional and only used when explicitly configured. JARVIS never silently switches from local to paid cloud inference.
- **Human control over actions.** A bounded agent runtime, explicit tool permissions, approvals for consequential writes, and an auditable action history.
- **More than a chatbot.** The long-term product includes planning, research with citations, reviewable memory, reminders, focus sessions, learning support, project intelligence, and workflow automation — sequenced across the roadmap, not all in MVP.
- **Useful without DAYMARK.** DAYMARK is an optional productivity integration. JARVIS connects only through authenticated DAYMARK APIs, never its database.
- **Open-source quality.** Reproducible setup, tests, security reporting, portable configuration, and documentation that evolves with the code.

Full foundational requirements are in [docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md) and [docs/PRD.md](docs/PRD.md).

## Current status (Phase 0)

Completed in this foundation pass:

- Planning baseline preserved and reviewed ([docs/BASELINE_REVIEW.md](docs/BASELINE_REVIEW.md)).
- Detailed PRD, feature specs, architecture companions, security threat model, data and API conventions, testing strategy, release strategy, and ADR updates.
- Environment report and read-only DAYMARK discovery report.
- Coding-agent workspace: [AGENTS.md](AGENTS.md), [CLAUDE.md](CLAUDE.md), `.claude/rules/`, `.claude/skills/`, `.claude/agents/`, and deterministic hooks.
- Repository hygiene: `.gitignore` (including ignored local PDF/ZIP reference inputs), `.env.example`, issue/PR templates, SHA-pinned minimal CI workflow proposal, and stdlib-only verification scripts.
- Phase 0.1 audit remediation: cross-platform hook tests, expanded PowerShell/secret/nested-command guards, Read/Grep/Glob secret-read guard, fail-closed PreToolUse hooks, and documentation consistency fixes ([CHANGELOG.md](CHANGELOG.md)).
- Phase 0.3 audit remediation: strengthened shell segmentation/wrapper/heredoc/recursion parsing, secret wildcard/directory and shell-reader coverage, strict DAYMARK read-only Git validation, `find`/`git clean` parsing, protected reference artifacts and guardrail files, and expanded cross-platform regression tests (234 tests). Hook limitations are documented in [docs/AGENT_WORKSPACE.md](docs/AGENT_WORKSPACE.md); hooks are heuristics, not a sandbox.
- Phase 0.5 audit remediation: path-qualified/prefix/BusyBox/Toybox and PowerShell abbreviation/switch handling, `find` action and OR/negation delete parsing, full-path secret directory/wildcard/write/delete coverage, shell protected-write enforcement, relative DAYMARK cwd tracking, quote-aware heredoc parsing, fail-closed malformed hook input, and expanded cross-platform regression tests (387 tests). Broad Grep directory globs remain a documented residual limitation; hooks are heuristics, not a sandbox ([docs/AGENT_WORKSPACE.md](docs/AGENT_WORKSPACE.md)).
- Phase 0.7 protected-file guard remediation: directory-destination copy/move effective targets and PowerShell colon-bound path parameters (`-Path:`, `-LiteralPath:`, `-FilePath:`, `-Destination:`) are now checked against protected guardrail/reference files; regression suite expanded to 441 tests. Hooks remain heuristics, not a sandbox.

- Phase 1.1 core AI chat assistant: FastAPI backend (`backend/`) with SQLite conversation persistence, Ollama streaming provider adapter, structured errors/SSE events; React/TypeScript/Vite/Tailwind frontend (`frontend/`) with JARVIS chat UI, conversation history, provider status, clear/new conversation, loading/error states; 17 backend tests + 5 frontend tests.
- Phase 2.1 agent runtime and tools: modular tool registry and central executor with strict validation, read-only permission/approval boundary, timeouts, bounded tool calls/iterations, execution trace persistence, SSE tool events, and visible frontend tool activity for `calculator`, `current_datetime`, and `text_analyzer`. Verified with deterministic tests (67 backend, 7 frontend) and a real local Ollama tool-calling run.
- Phase 3.1 DAYMARK contract gate: read-only `GET /api/v1/integrations/daymark/status` and minimal sidebar status card were added when DAYMARK lacked a verified auth contract. That historical blocked state is superseded by Phase 3.3 below.
- Phase 3.3 DAYMARK connector foundation: server-side AES-256-GCM credential storage (`JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY`, fail-closed when missing/invalid), owner-scoped credential persistence, GET-only DAYMARK HTTP client, real connection validation against `GET /api/v1/integrations/external/projects?page=1&page_size=1`, connection-management API (`GET status`, `PUT/DELETE credentials`, `POST validate`), and sidebar management UI with masked input, validate/replace/disconnect confirmation, and safe error states. The temporary implicit `local` owner scope from Phase 3.3 is replaced by authenticated user IDs in Phase 3.4. Retrieval endpoints and agent tools were added later in Phase 3.5.
- Phase 3.4 authentication and session foundation: `users` and `user_sessions` tables (additive; existing data preserved), deliberate one-time first-owner bootstrap (`GET /api/v1/auth/setup-status`, `POST /api/v1/auth/setup` requiring configured `JARVIS_BOOTSTRAP_TOKEN`; registration disabled by default), login/logout/refresh, cookie-based `/api/v1/auth/me`, Argon2id password hashing via `argon2-cffi`, opaque 256-bit session tokens stored only as SHA-256 hashes, HttpOnly SameSite=Lax cookie (`Secure` enforced in production, Path `/api`), server-side expiry/revocation/disabled-account checks, session-bound `X-CSRF-Token` synchronizer CSRF protection with constant-time validation, trusted-origin checks for login/setup/refresh/logout, bounded per-IP in-process rate limiting on login/setup, authentication on all private APIs, authenticated user ID as the DAYMARK owner scope, atomic migration of legacy unambiguous `local` credentials/conversations to the first owner during bootstrap, and React setup/login/session-restoration/logout screens. See the migration note below and [docs/DAYMARK_INTEGRATION.md](docs/DAYMARK_INTEGRATION.md).
- Phase 3.5 DAYMARK read-only retrieval: six authenticated GET-only JARVIS endpoints under `/api/v1/integrations/daymark/` (`tasks`, `tasks/{task_id}`, `projects`, `projects/{project_id}`, `projects/{project_id}/milestones`, `projects/{project_id}/milestones/{milestone_id}`) backed by typed Pydantic validation of the documented DAYMARK external API, bounded pagination (page ≥ 1, page_size 1–100, default 25), documented task/project filters and sorting, safe upstream error mapping (including 401/403/404/405/422/429/5xx, timeouts, redirects, invalid responses), owner-scoped credential use from the authenticated session only, a read-only DAYMARK data browser in the frontend (Tasks and Projects tabs with pagination, expandable details, project milestones and milestone details, loading/empty/error/disconnected states), and five read-only agent tools (`daymark_list_tasks`, `daymark_get_task`, `daymark_list_projects`, `daymark_get_project`, `daymark_list_project_milestones`) using the authenticated owner context and bounded page sizes. No DAYMARK write endpoint or write tool exists.

Not yet done (requires approval or later phases):

- No memory, planner, reminders, research, or workflow automation yet. No OAuth/social login, email verification, email password reset, org/RBAC/admin dashboard, or DAYMARK write operations exist; see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DAYMARK_INTEGRATION.md](docs/DAYMARK_INTEGRATION.md). DAYMARK retrieval has not been verified against a live DAYMARK instance in this environment (automated tests use mocked upstream responses).
- No license has been selected; there is intentionally no `LICENSE` file yet. Apache-2.0 is a candidate, **not** an approved decision ([docs/DECISIONS.md](docs/DECISIONS.md)).
- No commit has been created for Phase 0 work (status as of 2026-12-18).

## Quick start — local chat (Phase 1.1)

Prerequisites: Python 3.12+ with `uv`, Node.js 20.19+/22.12+, npm, and a running Ollama instance with at least one model installed.

```powershell
# 1. Configure local Ollama (copy .env.example to .env and set the model)
Copy-Item .env.example .env
# Edit .env: set JARVIS_OLLAMA_MODEL to an installed model, e.g. qwen2.5:1.5b
# List models with: ollama list

# 2. Backend (default http://127.0.0.1:8001)
cd backend
uv sync --extra dev
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8001

# 3. Frontend (separate terminal, http://127.0.0.1:5173)
cd frontend
npm install
npm run dev
```

The frontend proxies `/api` to the backend on port 8001. On first open, JARVIS detects an empty database and shows the one-time account setup screen; thereafter it asks you to sign in and restores the session from the HttpOnly cookie on reload. The active provider (`Ollama`) and configured model are shown in the chat header. When the model chooses a tool, JARVIS streams `tool_start`/`tool_result`/`tool_error` events and displays tool activity in the chat workspace; tool execution traces are stored with the conversation. If Ollama is stopped, the model is missing, or `JARVIS_OLLAMA_MODEL` is unset, the UI shows an explicit status/error and restores the input where possible. JARVIS never silently switches to a cloud provider.

Tests:

```powershell
cd backend; uv run --extra dev pytest
cd ..\frontend; npm test
```

Key environment variables (see [.env.example](.env.example)):

- `JARVIS_OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`)
- `JARVIS_OLLAMA_MODEL` (required; no model name is hardcoded in application code)
- `JARVIS_OLLAMA_TIMEOUT_SECONDS` (default `120`)
- `JARVIS_AGENT_MAX_TOOL_CALLS` (default `5`) / `JARVIS_AGENT_MAX_ITERATIONS` (default `4`)
- `JARVIS_DATABASE_URL` (default `sqlite:///./data/jarvis.db`)
- `JARVIS_API_HOST` / `JARVIS_API_PORT` (default `127.0.0.1` / `8001`)
- `JARVIS_CORS_ORIGINS` (comma-separated explicit frontend origins; wildcard is rejected because credentialed CORS is enabled)
- `JARVIS_BOOTSTRAP_TOKEN` (server-side one-time setup code required for the first-owner bootstrap; empty = fail closed)
- `JARVIS_AUTH_LOGIN_RATE_LIMIT` (default `5`) / `JARVIS_AUTH_SETUP_RATE_LIMIT` (default `3`) / `JARVIS_AUTH_RATE_LIMIT_WINDOW_SECONDS` (default `60`)
- `JARVIS_SESSION_LIFETIME_SECONDS` (default `86400`; allowed `60`–`2592000`)
- `JARVIS_SESSION_COOKIE_SECURE` (optional bool in development; production always forces `Secure`)
- `JARVIS_SESSION_COOKIE_PATH` (default `/api`)
- `VITE_API_BASE_URL` (public frontend API base, default `/api/v1`)
- `JARVIS_DAYMARK_API_BASE_URL` (DAYMARK instance base URL; HTTPS required in production, HTTP allowed only for localhost development)
- `JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY` (server-side base64url-encoded 32-byte key; required to save/read the DAYMARK credential; never put it in `VITE_*`)
- `JARVIS_DAYMARK_CONNECT_TIMEOUT_SECONDS` / `JARVIS_DAYMARK_REQUEST_TIMEOUT_SECONDS` (bounded outbound timeouts, default `5` / `10`)

## Authentication, sessions, and CSRF (Phase 3.4)

- **First-run setup / deliberate bootstrap:** when the `users` table is empty, opening the frontend (or calling `GET /api/v1/auth/setup-status`) reports setup is required. The initial owner can only be created by supplying the one-time setup code configured in the server-side `JARVIS_BOOTSTRAP_TOKEN` environment variable (`POST /api/v1/auth/setup` with `bootstrap_token`, or the **Setup code** field on the setup screen). If the token is unset/empty, bootstrap fails closed with `503 bootstrap_not_configured`; a wrong token returns `403 invalid_bootstrap_token`. Create the initial account atomically; concurrent or later setup attempts receive `409 setup_already_completed`. Generate the setup code locally with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and put it only in the git-ignored `.env` (never commit or log it). After the owner exists, clear/remove the setup token if you wish; setup is permanently unavailable. **Public registration is disabled by default and no registration endpoint exists.** No default account or password is ever created. Passwords must be at least 12 characters (max 256) and are stored only as Argon2id hashes (`argon2-cffi` 25.1.0, random per-password salt, constant-time verification).
- **Sessions:** after setup/login, the backend returns only the CSRF token and a safe user object; the raw opaque session token (256 bits) is sent solely in the `jarvis_session` cookie. Only its SHA-256 digest is stored in `user_sessions`. Cookie flags: `HttpOnly`, `SameSite=Lax`, `Path=/api`, no `Domain`, configurable lifetime; `Secure` is always enabled when `JARVIS_ENV=production`/`prod` (and may be enabled locally with `JARVIS_SESSION_COOKIE_SECURE=true`). Expired, revoked, or disabled-account sessions are rejected server-side. `POST /api/v1/auth/refresh` rotates the session token and CSRF token and immediately invalidates the old token; `POST /api/v1/auth/logout` revokes the server-side session and clears the cookie.
- **CSRF:** every authenticated mutation (conversations, messages, DAYMARK credential PUT/DELETE/validate, refresh, logout) requires the session-bound `X-CSRF-Token` header; missing, invalid, cross-session, or query-string-only tokens are rejected with `403 csrf_failed`. Login/setup/logout/refresh also reject untrusted `Origin`/`Referer`/`Sec-Fetch-Site: cross-site` browser requests. SameSite cookies are treated as defence in depth, not a replacement for synchronizer tokens. Frontend keeps the CSRF token only in memory and never stores session tokens/CSRF tokens in `localStorage`/`sessionStorage`.
- **Rate limiting:** login attempts (default 5 per 60s) and setup/bootstrap attempts (default 3 per 60s) are limited per direct client IP with a bounded in-process sliding window; exceeding a limit returns `429 rate_limited` with `Retry-After` and `error.details.retry_after_seconds`. Limits are configurable via `JARVIS_AUTH_LOGIN_RATE_LIMIT`, `JARVIS_AUTH_SETUP_RATE_LIMIT`, and `JARVIS_AUTH_RATE_LIMIT_WINDOW_SECONDS`. The limiter is per-process and resets on restart; multi-worker/behind-proxy deployments should add a shared/reverse-proxy limiter because forwarded headers are not trusted.
- **Protected APIs:** `/api/v1/health`, `/api/v1/auth/setup-status`, `/api/v1/auth/setup`, and `/api/v1/auth/login` are public. All other application APIs (providers, conversations/messages, tool executions, DAYMARK status/validate/credentials, `/auth/me`, `/auth/refresh`, `/auth/logout`) require a valid session.
- **Recovery if the initial password is lost:** there is intentionally no unauthenticated password-reset API or email flow. Because JARVIS is self-hosted, an operator with trusted local access to the server and database can stop the backend, back up `backend/data/jarvis.db`, and (a) remove the `users`/`user_sessions` rows using the `sqlite3` CLI to return to first-run setup, or (b) replace the stored Argon2id hash with a newly generated hash using the maintained library. Recreating the account does not delete legacy conversations or DAYMARK credentials; those must be reassigned explicitly (see below).
- **Legacy data from before Phase 3.4:** before authentication there was one implicit local owner (`owner_scope = 'local'`). **During the first-owner bootstrap**, `POST /api/v1/auth/setup` atomically reassigns those unambiguous `local` rows (conversations, messages, tool executions, and DAYMARK credentials) to the new authenticated owner's user ID in the same transaction that creates the account. Encrypted credential ciphertext and metadata are unchanged and remain decryptable with the same `JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY`; running the migration helper again is an idempotent no-op. If an owner account already exists while `local` rows still remain (for example after a manual upgrade or a partial operator workflow), those rows stay hidden and are not guessed or auto-assigned; back up the database, inspect, and explicitly reassign with the verified user UUID:

  ```sql
  -- Back up the database file and inspect before modifying anything.
  SELECT id, owner_scope, title FROM conversations WHERE owner_scope = 'local';
  SELECT id, owner_scope, provider, created_at FROM integration_credentials WHERE owner_scope = 'local';
  -- After verifying the target user id, explicitly reassign:
  UPDATE conversations SET owner_scope = '<user-uuid>' WHERE owner_scope = 'local';
  UPDATE messages SET owner_scope = '<user-uuid>' WHERE owner_scope = 'local';
  UPDATE tool_executions SET owner_scope = '<user-uuid>' WHERE owner_scope = 'local';
  UPDATE integration_credentials SET owner_scope = '<user-uuid>' WHERE owner_scope = 'local' AND provider = 'daymark';
  ```

- **Production deployment:** set `JARVIS_ENV=production` so cookies are `Secure`, serve JARVIS only behind HTTPS/TLS (reverse proxy), set `JARVIS_CORS_ORIGINS` to explicit trusted HTTPS origins (wildcard is rejected), and ensure reverse-proxy `Origin`/`X-Forwarded-*` handling is correct. Authentication tests passing does not make the app production-ready; review [docs/DECISIONS.md](docs/DECISIONS.md), [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), and operational/recovery guidance before exposing it.

## DAYMARK connection setup (optional, read-only)

Prerequisite: a DAYMARK Phase 3.4+ instance and a DAYMARK read-only integration credential (`dmi_<43 url-safe base64 characters>`) created in DAYMARK's Settings → Integration credentials UI. The raw credential is shown only once by DAYMARK; paste it directly into JARVIS and never put it in browser storage, source control, logs, or query parameters.

1. Generate a 256-bit encryption key locally and add it to the git-ignored `.env`:

   ```powershell
   python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
   # Set JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY=<generated value>
   # Set JARVIS_DAYMARK_API_BASE_URL=http://127.0.0.1:8000 (local) or https://... (production)
   ```

2. Restart the JARVIS backend, sign in to your JARVIS account, open the sidebar DAYMARK card, paste the credential into the masked field, and choose **Connect DAYMARK**. The credential is encrypted with AES-256-GCM before it is written to SQLite and is owned by the authenticated user's ID (operations require the session cookie plus the `X-CSRF-Token` header for mutations).
3. Choose **Validate connection**. JARVIS calls `GET /api/v1/integrations/external/projects?page=1&page_size=1` with `Authorization: Bearer dmi_...` and only reports `connected` after a valid contract response. Saving alone reports `configured`, not connected.
4. Use **Replace credential** to rotate, or **Disconnect** (with confirmation) to delete the stored credential from JARVIS. **Note:** trust/error states are refreshed on validation; a revoked or invalid stored credential also updates status when a retrieval request is rejected. If an authenticated user has no stored credential, retrieval endpoints return `409 integration_not_configured`.
5. When the connection is valid, choose **Browse DAYMARK data** in the DAYMARK card to open the read-only browser (Tasks and Projects tabs with pagination, expandable task/project/milestone details). The browser fetches real API data through the authenticated JARVIS session, keeps retrieved records only in component memory, and clears them on close/logout/account change. Expired or revoked credentials show an actionable error and never fabricate empty results.
6. Ask JARVIS in chat to list/get your DAYMARK tasks, projects, or project milestones. The agent exposes five read-only tools (`daymark_list_tasks`, `daymark_get_task`, `daymark_list_projects`, `daymark_get_project`, `daymark_list_project_milestones`) with bounded page sizes (maximum 25 for agent calls), validated UUID arguments, and owner identity derived from the authenticated chat session; the model cannot supply arbitrary URLs, tokens, or owner IDs.

Back up the encryption key securely and separately from the database; losing it means stored credentials cannot be decrypted and must be replaced from DAYMARK. Rotating the key requires re-entering the credential (there is no automatic re-encryption job yet). If the key is missing or invalid, the connector fails closed with a clear configuration error. Unambiguous legacy `owner_scope = 'local'` rows migrate atomically to the initial owner during first-owner bootstrap; any remaining `local` rows after an owner exists require explicit operator reassignment (see the migration note above). See [docs/DAYMARK_INTEGRATION.md](docs/DAYMARK_INTEGRATION.md) for the full contract, API, error mapping, and security limitations.

## Documentation map

The original project documents under `docs/` are the **baseline source of truth**. New documents build around them and record any proposed changes in [docs/BASELINE_REVIEW.md](docs/BASELINE_REVIEW.md).

| Document | Purpose |
|---|---|
| [docs/README.md](docs/README.md) | Original project overview and documentation index |
| [docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md) | Baseline product vision, users, capabilities, MVP scope |
| [docs/PRD.md](docs/PRD.md) | Detailed PRD with requirement IDs, journeys, NFRs, acceptance criteria |
| [docs/FEATURE_SPECIFICATIONS.md](docs/FEATURE_SPECIFICATIONS.md) | Feature-level behaviour, permissions, errors, acceptance criteria |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Baseline system design and component responsibilities |
| [docs/COMPONENT_BOUNDARIES.md](docs/COMPONENT_BOUNDARIES.md) | Ownership, dependency rules, interfaces, isolation boundaries |
| [docs/DATA_ARCHITECTURE.md](docs/DATA_ARCHITECTURE.md) | Conceptual entities, ownership scoping, migrations, retention |
| [docs/API_CONVENTIONS.md](docs/API_CONVENTIONS.md) | Proposed REST/SSE conventions, errors, auth, versioning |
| [docs/TECH_STACK.md](docs/TECH_STACK.md) | Verified versions, compatibility, alternatives, recommendations |
| [docs/SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md) | Baseline security and privacy requirements |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) | Assets, actors, trust boundaries, threats and mitigations |
| [docs/DAYMARK_INTEGRATION.md](docs/DAYMARK_INTEGRATION.md) | Baseline integration contract and discovery requirements |
| [docs/DAYMARK_DISCOVERY_REPORT.md](docs/DAYMARK_DISCOVERY_REPORT.md) | Read-only findings from the existing DAYMARK repository |
| [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) | Phased delivery plan and current Phase 0 status |
| [docs/RELEASE_STRATEGY.md](docs/RELEASE_STRATEGY.md) | Versioning, v0.1.0 scope, release gates, distribution |
| [docs/DEVELOPMENT_WORKFLOW.md](docs/DEVELOPMENT_WORKFLOW.md) | Local setup, quality gates, Git and contribution workflow |
| [docs/TESTING_STRATEGY.md](docs/TESTING_STRATEGY.md) | Test levels, security suite, fixtures, CI proposal |
| [docs/DECISIONS.md](docs/DECISIONS.md) | ADR log (ADR-001 to ADR-008 baseline, new ADRs appended) |
| [docs/ENVIRONMENT_REPORT.md](docs/ENVIRONMENT_REPORT.md) | Verified local toolchain, hardware, services, ports |
| [docs/AGENT_WORKSPACE.md](docs/AGENT_WORKSPACE.md) | How `.claude/` rules, skills, subagents, and hooks work |
| [docs/BASELINE_REVIEW.md](docs/BASELINE_REVIEW.md) | Baseline preservation record, proposed changes, open conflicts |
| [docs/REPOSITORY_STRUCTURE.md](docs/REPOSITORY_STRUCTURE.md) | Target repository layout (target, not current state) |

## Repository layout (current vs target)

Current Phase 0 contents:

```text
jarvis/
├── README.md, AGENTS.md, CLAUDE.md, CONTRIBUTING.md, SECURITY.md, CHANGELOG.md
├── .env.example, .gitignore
├── .github/                 # issue/PR templates and initial CI proposal
├── .claude/                 # rules, skills, subagents, hooks, settings
├── docs/                    # baseline and Phase 0 documentation
└── scripts/                 # stdlib-only verification tooling
```

The target application layout (`backend/`, `frontend/`, `desktop/`, `e2e/`) is defined in [docs/REPOSITORY_STRUCTURE.md](docs/REPOSITORY_STRUCTURE.md). Those directories are intentionally **not** created yet.

## Quick start (Phase 0 checks)

The application is not runnable yet. To verify the documentation and agent workspace with Python 3.12+ (3.14.6 verified):

```powershell
python scripts/check_docs.py
python scripts/validate_workspace.py
python scripts/test_hooks.py
```

All three are stdlib-only and safe to run offline.

## Working on JARVIS

- Read [AGENTS.md](AGENTS.md) before contributing or running a coding agent.
- Follow the workflow in [docs/DEVELOPMENT_WORKFLOW.md](docs/DEVELOPMENT_WORKFLOW.md) and the agent workspace guide in [docs/AGENT_WORKSPACE.md](docs/AGENT_WORKSPACE.md).
- Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## License

No license has been finalized. Apache-2.0 is a candidate under review; see open questions in [docs/DECISIONS.md](docs/DECISIONS.md). Until a license is approved and a `LICENSE` file is added, all rights are reserved by default.
