# Changelog

All notable changes to JARVIS are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning will follow Semantic Versioning once releases begin (see `docs/RELEASE_STRATEGY.md`).

## [Unreleased]

### Added — Phase 3.5 DAYMARK read-only retrieval and agent tools (2026-12-20)

- Added six authenticated GET-only JARVIS endpoints under `/api/v1/integrations/daymark/` for tasks, task detail, projects, project detail, project milestones, and milestone detail. All queries use the credential owned by the authenticated user; client-supplied owner/credential IDs are never accepted.
- Extended `DaymarkHttpClient` with `get_json`: GET-only, restricted to the `/api/v1/integrations/external/` namespace, bearer token only in `Authorization`, bounded 1 MB responses, redirects refused, TLS verification preserved, and safe category mapping for 401/403/404/405/422/429/5xx/3xx/transport errors without raw upstream bodies or automatic retries.
- Added typed Pydantic models for the documented DAYMARK `TaskRead`, `ProjectRead`, `ProjectMilestoneRead`, paginated task/project lists, and unpaginated milestone lists; malformed, oversized, mismatched, or out-of-range response structures fail closed with safe error codes.
- Added bounded pagination (default 25, max 100; invalid page/page_size/filter/sort/UUID parameters rejected with 422 before any upstream call) and documented task/project filters and sorting forwarded as upstream parameters only.
- Added `AppError` subclasses for safe retrieval error mapping (`daymark_credential_rejected` 403, `daymark_insufficient_scope` 403, `daymark_account_disabled` 403, `daymark_not_found` 404, `daymark_rate_limited` 429 with `Retry-After`, `daymark_unavailable` 503, `daymark_invalid_response` 502, `daymark_unexpected_response` 502); upstream auth failures also update stored connection validation status.
- Added server-side tool-owner context propagation (`tools/context.py`) from `ChatService` → `AgentRuntime` → `ToolExecutor`, and five read-only agent tools (`daymark_list_tasks`, `daymark_get_task`, `daymark_list_projects`, `daymark_get_project`, `daymark_list_project_milestones`) with strict `extra="forbid"` arguments, bounded agent page sizes (max 25), UUID validation, and concise structured results. No write tool or raw HTTP tool exists.
- Added frontend DAYMARK data browser (`DaymarkDataPanel`) opened from the connected DAYMARK card: Tasks/Projects tabs, pagination, expandable task/project/milestone details, accessible dialog/tab/button semantics, loading/empty/error/disconnected states, safe error messages, and in-memory-only cache cleared on close/logout/account change (no browser storage).
- Added `test_daymark_retrieval.py` covering list/detail parsing, nullable fields, filters/sorting, pagination bounds, malformed/oversized/mismatched responses, upstream error/timeout/redirect mapping, credential-not-configured, missing encryption key, unauthenticated rejection, GET-only enforcement, two-user credential isolation, credential override attempts, agent tool registration/arguments/bounds/owner isolation/runtime propagation; added frontend `DaymarkDataPanel.test.tsx` and an App logout/account cache-isolation test. Updated earlier tests that asserted retrieval endpoints/tools did not yet exist.
- Updated `README.md`, `docs/DAYMARK_INTEGRATION.md`, `docs/ARCHITECTURE.md`, `docs/FEATURE_SPECIFICATIONS.md`, `docs/IMPLEMENTATION_ROADMAP.md`, `docs/DECISIONS.md` (ADR-024), `docs/BASELINE_REVIEW.md`, and `CHANGELOG.md`. No new backend or frontend dependency was added.

### Changed — Phase 3.4 authentication, sessions, and CSRF (2026-12-20)

- Added minimal `users` and `user_sessions` tables additively via existing schema creation; existing `integration_credentials`, conversations, messages, and tool traces are preserved. Unambiguous legacy `owner_scope = 'local'` rows are migrated atomically to the initial owner during first-owner bootstrap (ciphertext unchanged; migration helper idempotent); any remaining `local` rows after an owner exists are not guessed and operator reassignment SQL is documented.
- Added Argon2id password hashing via `argon2-cffi==25.1.0` (ADR-021) with unique per-password salts, 12–256 character policy, generic login failures for unknown/wrong/disabled accounts, and dummy verification timing hygiene.
- Added deliberate one-time first-run setup (`GET /api/v1/auth/setup-status`, `POST /api/v1/auth/setup`) requiring the server-configured `JARVIS_BOOTSTRAP_TOKEN` setup code (constant-time compare; fails closed `503` when unset; `403` on mismatch), with concurrent-request protection; registration is disabled by default (no register endpoint), and no default accounts/passwords exist. Added bounded in-process per-IP rate limiting for login/setup (`429` + `Retry-After`, configurable via `JARVIS_AUTH_*` env vars; ADR-023).
- Added login, `/auth/me`, session restoration, refresh rotation, and logout (`POST /api/v1/auth/login|refresh|logout`). Session tokens are 256-bit opaque values stored only as SHA-256 digests and sent solely in the HttpOnly `SameSite=Lax` `jarvis_session` cookie (`Path=/api`, configurable lifetime, `Secure` enforced in production).
- Added session-bound CSRF synchronizer tokens (`X-CSRF-Token`, constant-time compare, returned via setup/login/me/refresh) on all authenticated mutations; login/setup/logout/refresh also validate browser origins. Wildcard credentialed CORS is rejected; CORS allows credentials for explicit origins.
- Protected all private APIs (providers, conversations/messages, tool executions, DAYMARK status/validate/credentials); only health, setup-status, setup, and login are public. `require_owner_scope()` now returns the authenticated user's ID (no fixed `local` value); ConversationService/TraceService/ChatService and DAYMARK credential operations are owner-scoped; added API-level two-user isolation tests.
- Added React auth experience: first-run setup screen, login, session restoration, protected app shell, logout, loading/error states, in-memory CSRF state, `credentials: "include"` and CSRF headers in existing API clients, and 401 redirect-to-login handling.
- Added backend tests for setup concurrency/uniqueness, password hashing, session cookies/expiry/revocation/rotation/disabled accounts, CSRF missing/invalid/cross-session/query rejection, origin checks, private-route protection, cross-user conversation/DAYMARK isolation, legacy local data preservation, CORS credentials, cookie security, and leak checks; added frontend auth/CSRF/session-flow tests.
- Updated `.env.example`, `README.md`, `docs/ARCHITECTURE.md`, `docs/DAYMARK_INTEGRATION.md`, `docs/DECISIONS.md` (ADR-021/ADR-022/ADR-023), `docs/BASELINE_REVIEW.md`, `docs/IMPLEMENTATION_ROADMAP.md`, `docs/FEATURE_SPECIFICATIONS.md` (Phase 3.4 status/limitations).

### Added — Phase 3.3 DAYMARK connector foundation (2026-12-20)### Added — Phase 3.3 DAYMARK connector foundation (2026-12-20)

- Added `backend/app/integrations/credentials/` with AES-256-GCM `CredentialCipher` (`v1.<nonce>.<ciphertext>` envelope, fresh nonce per encryption, AAD-bound version, fail-closed key parsing from `JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY`) and `CredentialStore` for owner-scoped `integration_credentials` persistence (unique owner+provider, encrypted credential, scopes, validation metadata).
- Added bounded GET-only `DaymarkHttpClient` with base URL validation/normalization (HTTPS in production, loopback HTTP only in development), Authorization-header-only bearer auth, timeouts, redirect refusal, TLS verification enabled, single shared client closed at shutdown, and safe mapping for 401/403/404/405/422/429/5xx/network/timeout/invalid responses.
- Rebuilt `DaymarkIntegrationService` around configure/replace, real validation via `GET /api/v1/integrations/external/projects?page=1&page_size=1`, disconnect, and safe connection status (`not_configured`, `configured`, `connected`, `invalid_credentials`, `insufficient_scope`, `account_disabled`, `unavailable`, `error`); only contract-conforming 200 responses report connected.
- Added API endpoints `GET /api/v1/integrations/daymark/status`, `PUT /api/v1/integrations/daymark/credentials`, `POST /api/v1/integrations/daymark/validate`, `DELETE /api/v1/integrations/daymark/credentials`; added `require_owner_scope()` server-side boundary using existing local single-user scope and rejecting/ignoring client-supplied owner fields.
- Extended sidebar `DaymarkStatusCard` with masked credential input, Connect/Validate/Replace/Disconnect-confirm workflows, pending/success/error states, safe error mapping, and no credential persistence in browser storage/URLs/logs. Credential input clears after successful submission.
- Added backend tests for encryption, client behavior, API/service lifecycle, failure mapping, secret non-exposure, and service-level owner-scope isolation; updated/added frontend tests; full suites pass (152 backend, 26 frontend) with ruff, TypeScript, ESLint, and Vite build clean.
- Added `cryptography==46.0.3` dependency (with transitive `cffi`, `pycparser`) for maintained AEAD support; documented provenance/license and decision in ADR-019.
- Updated `.env.example`, `README.md`, `docs/DAYMARK_INTEGRATION.md`, `docs/ARCHITECTURE.md`, `docs/IMPLEMENTATION_ROADMAP.md`, `docs/FEATURE_SPECIFICATIONS.md`, `docs/DECISIONS.md`, and `docs/BASELINE_REVIEW.md`. No DAYMARK repository files were accessed/modified.
- **Blocker recorded:** JARVIS has no multi-user authentication, per-user identity, sessions, or CSRF protection. Connector management uses the existing implicit local single-user owner scope and must remain loopback-only; multi-user per-user credential ownership (acceptance requirement) is not complete until JARVIS authentication lands. No task/project/milestone retrieval endpoints or agent tools were added (next phase).

### Changed — Phase 3.2 DAYMARK contract verification (2026-12-20)

- Read-only source inspection of DAYMARK (HEAD `58a118b`; working tree already contained uncommitted changes) confirmed it remains single-user with no authentication, user/account model, per-user ownership/tenant isolation, external credentials/scopes/revocation, rate limiting, CORS middleware, or TLS configuration.
- Documented exact existing unauthenticated read endpoints/schemas/query parameters for tasks, projects, and milestones with source file references; verified pagination and error envelope behavior.
- Appended Phase 3.2 addendum to `docs/DAYMARK_INTEGRATION.md` and §8 to `docs/DAYMARK_DISCOVERY_REPORT.md`; added ADR-018 recommending user-scoped read-only external credentials (OAuth authorization-code + PKCE preferred, or scoped revocable integration token) and listing required DAYMARK changes.
- Implementation readiness remains **BLOCKED**; no DAYMARK files were modified and no connector/credential flow/tools were implemented.

### Added — Phase 3.1 DAYMARK contract gate (2026-12-20)

- Added `backend/app/integrations/daymark/` boundary with typed, non-secret `DaymarkIntegrationStatus`, `DaymarkIntegrationService`, and fail-closed `IntegrationContractUnavailableError`.
- Added `GET /api/v1/integrations/daymark/status` reporting `blocked`, `read_only: true`, `connected: false`, `contract_verified: false`, empty capabilities, and missing prerequisites; no DAYMARK HTTP paths, credential flow, connection storage, or agent tools were invented.
- Added minimal sidebar DAYMARK status card showing read-only/not-connected state without fake connect/disconnect actions.
- Documented verified contract gaps and blocked Phase 3.1 steps in `docs/DAYMARK_DISCOVERY_REPORT.md` §7 and `docs/FEATURE_SPECIFICATIONS.md`; `.env.example` clarifies `JARVIS_DAYMARK_API_BASE_URL` is a placeholder and does not enable an integration.
- Added backend tests for honest status, secret-field absence, no fake endpoints/tools, and fail-closed contract gate; frontend test for blocked status card.

### Added — Phase 2.1 agent runtime and read-only tools (2026-12-19)

- Added modular tool system: `backend/app/tools/` with `Tool` interface/metadata, Pydantic input schemas, structured `ToolResult`, `ToolRegistry` (duplicate/invalid registration protection), and central `ToolExecutor` enforcing validation, permission/approval boundaries, and per-tool timeouts.
- Added read-only tools: safe AST-based `calculator`, `current_datetime` (local/UTC + optional timezone when available), and `text_analyzer` (word/character/sentence/paragraph/line/unique-word/average-length statistics).
- Added bounded `AgentRuntime` (`backend/app/agent/runtime.py`) using provider-native tool calling through the existing provider abstraction, multiple tool calls per turn, max tool calls/iterations limits, safe tool-result feedback, and provider fallback when tools are unsupported.
- Extended provider abstraction and Ollama adapter with streaming tool definitions/calls (`stream_with_tools`), tool result serialization, and native Ollama `/api/chat` tool schema.
- Added `ToolExecution` persistence and `TraceService` plus `GET /api/v1/conversations/{id}/tool-executions`; conversation detail now includes `tool_executions`.
- Integrated agent runtime into `ChatService` with SSE `tool_start`, `tool_result`, and `tool_error` events while preserving Phase 1.1 chat streaming, persistence, and errors.
- Updated frontend with tool activity panel, streamed tool event parsing, persisted trace loading, and tests; expanded backend tests to 67 and frontend tests to 7.
- Verified real Ollama runtime (`qwen2.5:1.5b`) calculator and datetime tool calls, trace persistence, and multi-turn conversation context.

### Added — Phase 1.1 core AI chat assistant (2026-12-19)

- Added `backend/` FastAPI application with configuration (`JARVIS_` env settings), SQLite/SQLAlchemy conversation and message persistence, structured error envelope, provider health/status endpoints, SSE streaming chat, and a model-provider abstraction with an Ollama `/api/chat` streaming adapter.
- Added `frontend/` React 19 + TypeScript + Vite + Tailwind CSS chat interface with JARVIS branding, streaming message rendering, conversation history list, new/clear conversation actions, provider/model/status visibility, Enter-to-send composer, loading/generation/error states, and responsive dark layout.
- Added backend tests (API, streaming, validation, errors, persistence, Ollama adapter) and frontend Vitest/Testing Library tests.
- Updated `.env.example` and `README.md` with local chat setup and configuration instructions.


### Added — Phase 0 engineering foundation

- Preserved the original project plan documents under `docs/` and added a baseline review (`docs/BASELINE_REVIEW.md`).
- Added detailed PRD, feature specifications, component boundaries, data architecture, API conventions, tech stack review, threat model, testing strategy, release strategy, environment report, DAYMARK discovery report, and agent workspace documentation.
- Added `AGENTS.md` and `CLAUDE.md` root instructions, scoped `.claude/rules/`, twelve reusable `.claude/skills/`, and four read-only specialist subagents.
- Added deterministic hooks for destructive shell command/PowerShell guarding, protected file-write guarding, secret-read guarding (Read/Grep/Glob), and documentation link checking.
- Added `.gitignore`, `.env.example`, `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, GitHub issue/PR templates, and an initial CI workflow proposal.
- Added stdlib-only verification scripts: `scripts/check_docs.py`, `scripts/validate_workspace.py`, `scripts/test_hooks.py`.

### Changed — Phase 0.1 audit remediation (2026-12-18)

- Made `scripts/test_hooks.py` cross-platform (Windows + Linux, including POSIX path regression cases) and expanded hook regression coverage to 165 tests.
- Hardened `guard_bash.py`: PowerShell environment/alias/pipeline/wrapper recursive-delete detection, interpreter/dd/secret-file protections, heredoc-aware parsing, `eval`/command-substitution/`xargs`/`find -delete` checks, and false-positive fixes (docs `.env` searches, localhost-piped Python, read-only DAYMARK git commands, dry-run `git clean`).
- Added `guard_secret_read.py` PreToolUse guard for `Read|Grep|Glob` secret paths; shared secret-path helpers in `_hook_common.py`.
- Configured `onFailure: "block"` for all PreToolUse security guards (fail closed) and `onFailure: "continue"` for the advisory PostToolUse docs check (ADR-016).
- Pinned CI actions to commit SHAs and set `persist-credentials: false` in `.github/workflows/ci.yml`.
- Ignored original local reference artifacts `JARVIS_Implementation_Plan.pdf` and `JARVIS_Markdown_Documentation.zip` via `.gitignore` without deleting/modifying them (ADR-017).
- Restored conversation archive as an explicit Phase 1 requirement; documented v0.1.0 scope interpretation and Phase 4 independence; updated tech-stack wording, DAYMARK discovery notes, environment snapshot notes, checker limitations, and hook documentation.
- Updated `docs/BASELINE_REVIEW.md` with the remediation record and phase 0.1 decisions; original baseline documents remain preserved.

### Changed — Phase 0.3 security remediation (2026-12-18)

- Hardened `guard_bash.py`: quote/escape-aware tokenization and chain splitting (single `&`, groups/braces, control bodies, redirections), command-prefix normalization, token-based wrapper parsing (`bash`/`sh`/`cmd`/`powershell`/`pwsh`, combined flags, option values), path-qualified/prefixed remote-pipe targets, pipeline `xargs`, heredoc/here-string execution-sink inspection, fail-closed recursion-depth denial, `find -delete` filter-order enforcement, `git clean --` option parsing, expanded secret-reader detection, and strict read-only DAYMARK Git validation plus copy/move direction handling.
- Expanded `guard_secret_read.py` in `_token_is_secret` for wildcard/directory secret patterns (`*.env`, `**/*.env`, `.ssh/*`, `**/.ssh/*`, `**/id_*`, `**/.aws/*`, `**/.gnupg/*`) while preserving safe templates and documentation-search checks.
- Protected `JARVIS_Implementation_Plan.pdf`, `JARVIS_Markdown_Documentation.zip`, `.claude/settings.json`, and the critical hook files from automated Edit/Write/NotebookEdit in `guard_file_write.py`; corrected its failure-path comment and documented the human-controlled maintenance procedure and symlink/TOCTOU limitation.
- Expanded `scripts/test_hooks.py` with S-01–S-07 regression cases (234 tests total) covering blocked and permitted behavior; no destructive command payloads are executed.
- Corrected documentation (AGENTS, README, AGENT_WORKSPACE, TESTING_STRATEGY, THREAT_MODEL, PRD, RELEASE_STRATEGY, DATA_ARCHITECTURE, BASELINE_REVIEW, IMPLEMENTATION_ROADMAP, DECISIONS) for hook limitations, hook counts, archive scope, and date-sensitive status statements.

### Changed — Phase 0.5 security hook remediation (2026-12-19)

- Hardened `guard_bash.py`: path-qualified prefix normalization by basename, BusyBox/Toybox applet handling, shell-wrapper parsing with case-insensitive PowerShell parameter abbreviations and `-Recurse:$true`/`$false` switch values, path-qualified/env/heredoc execution sinks, quote-aware heredoc scanning, `find -exec/-execdir/-ok/-okdir` inner destructive-command inspection, and `find -delete` OR/negation/grouping filter-order fixes.
- Expanded shell secret protection to full path components, directories, wildcards, redirects, reads/listings, copies, writes, and deletions, while preserving exact `.env.example`/`.sample`/`.template` copies and documentation searches.
- Added shell protected-write enforcement (redirects, copy/move/scp, deletes, `Set-Content`, `Add-Content`, `Out-File`, `tee`, `dd`, `sed -i`) for the reference artifacts and shared guardrail files, including `.claude/hooks/check_docs_hook.py`.
- Reworked DAYMARK mutation detection to track effective working directories across relative `cd` sequences (including `..`/`../daymark`), `git -C`, copy/move directions, redirects, and intervening commands while preserving read-only inspection and outbound copies.
- Made all three PreToolUse security hooks fail closed on empty, invalid JSON, missing required fields, and wrong-type hook input with explicit deny JSON and stderr diagnostics; added shared secret-path/protected-path helpers in `_hook_common.py`.
- Expanded `scripts/test_hooks.py` from 234 to 387 tests (Phase 0.5 F-01–F-11 regressions, denial-category assertions, malformed-input subprocess tests, neighboring bypass variants); broad Grep directory globs remain a documented residual limitation.
- Updated `docs/AGENT_WORKSPACE.md`, `docs/TESTING_STRATEGY.md`, `docs/THREAT_MODEL.md`, `AGENTS.md`, `SECURITY.md`, and `README.md` to describe implemented behavior and limitations accurately.

### Changed — Phase 0.7 protected-file guard remediation (2026-12-19)

- Closed F-12: copy/move detection now computes effective targets for directory destinations using source basenames, covering `cp`/`mv`/`Copy-Item`/`Move-Item` writes into `.claude`, `.claude/hooks`, and the repository root while preserving safe destinations and outbound read copies.
- Closed F-13: PowerShell path parameters now recognize case-insensitive colon-bound forms (`-Path:`, `-LiteralPath:`, `-FilePath:`, `-Destination:`) and recognized unambiguous abbreviations across protected writes, deletes, copies, and moves; recursive deletion of protected-project directories such as `.claude/hooks` is also denied.
- Added F-12/F-13 regression tests with protected-file denial-category assertions and safe neighboring cases; expanded `scripts/test_hooks.py` from 387 to 441 tests.
- Updated `docs/AGENT_WORKSPACE.md`, `docs/TESTING_STRATEGY.md`, `docs/THREAT_MODEL.md`, `AGENTS.md`, `SECURITY.md`, `README.md`, and `CHANGELOG.md` so documentation matches the implemented behavior and remaining heuristic limitations.

### Notes

- No application implementation exists yet.
- No license has been finalized; Apache-2.0 is a candidate pending approval.
- No Phase 0 commit has been created as of 2026-12-18, pending explicit approval.
