# JARVIS — Feature Specifications

**Status:** Phase 0 planning draft. **No feature is implemented.** Each specification states target behaviour and acceptance criteria for future phases.
**Normative sources:** [PRODUCT_SPEC.md](PRODUCT_SPEC.md), [PRD.md](PRD.md), [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md), [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md).

Feature statuses used below: `Not started` (all), `Blocked` (external prerequisite), `Later` (post-MVP roadmap). MVP means the v0.1.0 target defined in [PRD.md](PRD.md) §12 and [PRODUCT_SPEC.md](PRODUCT_SPEC.md) §8.

---

## Part A — MVP feature specifications (Phases 1–2 foundation)

### F-01 — Provider configuration, status, and explicit selection

**Roadmap:** Phase 1 · **Priority:** MVP · **Status:** Not started

- **Actors:** Self-hosted local user; future multi-user account owner.
- **Description:** Configure Ollama (base URL and model) and optionally one cloud provider with a user-provided credential. Show active provider, model, health, and known usage/cost information. Never fall back silently.
- **Inputs/configuration:** `JARVIS_OLLAMA_BASE_URL`, `JARVIS_OLLAMA_MODEL`, optional cloud provider name/key (proposed env variable names; server-side secrets, never bundled in frontend).
- **Behaviour:**
  - Startup validates configuration and exposes health/status for configured providers.
  - Model listing/selection where the provider supports it; otherwise configured model is shown explicitly.
  - Selecting a cloud provider requires explicit user action; UI states that data will be sent to that provider and that provider charges may apply.
  - Ollama unreachable → status `unavailable` with actionable error; cloud not configured → not offered as active silently.
  - Provider credentials stored as secret references; never returned by API responses or written to logs.
- **Permissions/approval:** Configuration changes are user-initiated; no agent tool may switch providers or add credentials.
- **Acceptance criteria:**
  - Local mode works with no cloud credential present.
  - `.env` secrets are not exposed in API responses, frontend bundles, or logs.
  - Stopping Ollama produces a clear status/error and no automatic cloud fallback.
  - Active provider and model are visible in the UI and recorded in responses/traces.
- **References:** PROV-01–PROV-08; ADR-003; `SECURITY_AND_PRIVACY.md` §3.

### F-02 — Persistent conversations and history

**Roadmap:** Phase 1 · **Priority:** MVP · **Status:** Not started

- **Description:** Create, list, open, rename, archive, delete (and export) conversations; persist messages across restarts.
- **Behaviour:**
  - Conversation and message records are owner-scoped (single local user in local deployment; authenticated user/workspace in multi-user).
  - History ordered deterministically; pagination for long histories (convention TBD at implementation, see API_CONVENTIONS).
  - Archived conversations are hidden from the default active list and remain available for restore/export unless deleted.
  - Empty, loading, and not-found states handled in UI.
- **Permissions:** No external writes. Chat mode has no persistence side effects beyond the user's own conversation data.
- **Acceptance criteria:**
  - Conversations and messages survive backend restart.
  - User can rename, archive, restore, delete, and export a conversation; archived conversations are excluded from the default list and deleted data is no longer returned.
  - Cross-user access is denied in multi-user mode (test required).
- **References:** CHAT-01, CHAT-03, CHAT-04, CHAT-07.

### F-03 — Streaming chat

**Roadmap:** Phase 1 · **Priority:** MVP · **Status:** Not started

- **Description:** Send a user message and stream assistant output via Server-Sent Events (SSE).
- **Behaviour:**
  - Request includes conversation, message content, active provider/model/mode.
  - Streaming emits incremental deltas and a terminal completion or error event (exact event names finalized in Phase 1).
  - Client can cancel an in-progress generation; server propagates cancellation to the provider.
  - If stream fails mid-way, partial/error state is shown and input is preserved.
- **Error states:** Provider offline, provider timeout, model missing, provider rate limit (cloud), invalid configuration — each with clear, non-fabricated message.
- **Acceptance criteria:**
  - Output streams incrementally; completion persists final message.
  - Cancellation stops generation and is reflected in UI.
  - Provider failure yields recoverable error and never a fabricated successful answer.
  - Automated tests cover streaming success, cancellation, and failure paths using a fake provider (no real cloud calls).
- **References:** CHAT-02, CHAT-05, PROV-07, AGENT-07.

### F-04 — Chat UI and visible operating mode

**Roadmap:** Phase 1 · **Priority:** MVP · **Status:** Not started

- **Description:** Minimal usable chat surface: conversation list, message thread, composer, streaming indicator, provider/model indicator, mode indicator, error/retry states.
- **Behaviour:**
  - Default mode is Chat; active mode always visible.
  - Keyboard accessible; semantic labels; visible focus; respects reduced motion.
  - Provider/status indicator links to provider settings; clear notice when offline.
  - No secrets rendered; no `dangerouslySetInnerHTML` of model output without sanitization.
- **Acceptance criteria:**
  - User can complete a conversation flow with mouse and keyboard.
  - Loading, empty, error, and streaming states are distinguishable.
  - UI never displays provider/model as different from what the backend reports.
- **References:** CHAT-06, NFR-A11Y-01, `ARCHITECTURE.md` §4.

### F-05 — Provider settings and basic activity surfaces

**Roadmap:** Phase 1–2 · **Priority:** MVP · **Status:** Not started

- **Description:** Provider configuration/status surface and basic activity view showing recent actions/events with redacted metadata.
- **Behaviour:**
  - Provider settings show configured local provider, model, health, optional cloud configuration state (not raw secrets), and explicit warnings about cloud data flow/cost.
  - Activity view lists recent events (conversation created/deleted, provider errors, later tool executions/approvals) with timestamp, category, summary, and result.
  - Secrets and message content are redacted from activity logs unless intentionally required and safely displayed.
- **Acceptance criteria:**
  - No secret values appear in any API response or UI view.
  - Activity entries exist for implemented events and are owner-scoped.
  - Cloud activation requires explicit confirmation.
- **References:** PROV-03, PROV-04, AGENT-05, AGENT-08.

### F-06 — Export and delete local data

**Roadmap:** Phase 1 · **Priority:** MVP · **Status:** Not started

- **Description:** Export a conversation (user-readable format such as JSON/Markdown; exact format confirmed in Phase 1) and delete conversation data.
- **Behaviour:**
  - Export is generated server-side from owner-scoped data; no secrets included.
  - Delete removes the conversation/messages (and related local metadata) for the owner; UI confirms destructive action.
  - Deletion outcome is reported only after persistence confirms it.
- **Acceptance criteria:**
  - Export round-trips readable content for a conversation.
  - Deleted conversation cannot be fetched by ID and is absent from list.
  - Cross-user export/delete attempts are denied in multi-user deployment.
- **References:** CHAT-04, CHAT-07, PRIV-01, PRIV-02.

### F-07 — Tool registry and read-only example tool

**Roadmap:** Phase 2 · **Priority:** MVP (foundation) · **Status:** Not started

- **Description:** A small, typed tool registry and one read-only example tool (chosen at implementation; must not expose arbitrary code/shell/filesystem access).
- **Tool declaration contract (from `ARCHITECTURE.md` §3):** stable name/description; JSON/Pydantic input schema; read/write classification; required permission; risk level; approval requirement; execution timeout; result schema; audit metadata.
- **Behaviour:**
  - Arguments validated strictly against schema before execution; invalid arguments rejected with structured errors.
  - Results verified against result schema/expected outcome before being reported as completed.
  - Tool execution logged with actor, tool, validated arguments (redacted as needed), result, failure, duration.
  - Unknown tools, disallowed tools, and calls exceeding limits are rejected.
- **Acceptance criteria:**
  - Tool with invalid/missing/extra arguments is rejected.
  - Read-only example tool executes within timeout and logs a trace.
  - No write tool is enabled in MVP default configuration.
  - Prompt-injection content cannot grant permissions or register tools.
- **References:** AGENT-02, AGENT-03, AGENT-05, AGENT-06, AGENT-10, ADR-005, ADR-008.

### F-08 — Bounded agent loop and approval foundation

**Roadmap:** Phase 2 · **Priority:** MVP (foundation) · **Status:** Not started

- **Description:** A small, testable agent runtime with an explicit bounded loop and an approval request model/API/UI foundation.
- **Limits (from `ARCHITECTURE.md` §3 and `SECURITY_AND_PRIVACY.md` §6):** maximum tool calls per turn, maximum wall-clock duration, token budget, cancellation, loop/repeated-call detection, per-tool timeout, output-size limits, rate limits per user/workspace.
- **Approval rules:**
  - Read-only tools may run without approval per policy; writes/external side effects require explicit approval (read-only first per ADR-008).
  - Approval shows tool, target, and relevant arguments; approval is bound to exact action + arguments; stale or modified-argument approvals are rejected.
  - Authorization is re-checked at execution time; approval expiry/no-reuse enforced.
  - Cancellation and timeout stop further tool calls.
- **Acceptance criteria:**
  - Looping/runaway tool calls terminate at configured limits.
  - Approval cannot be replayed for changed arguments or another user.
  - Every execution has a trace with result/failure; model cannot fabricate a completed write.
  - Security tests for injection, timeout, approval replay, and unauthorized tool execution exist.
- **References:** AGENT-01, AGENT-04, AGENT-05, AGENT-06, AGENT-07, AGENT-09, `SECURITY_AND_PRIVACY.md` §4–§6.

### F-09 — Install, configuration, and documentation

**Roadmap:** Phase 1 · **Priority:** MVP · **Status:** Not started

- **Description:** Documented local setup for backend and frontend, `.env.example` (present, proposal only), startup validation of configuration, and docs updated as behaviour lands.
- **Acceptance criteria:**
  - A new contributor can follow setup docs from a clean environment without Docker.
  - Misconfiguration fails with actionable messages; no silent cloud enablement.
  - README/docs reflect actual commands and verified versions; changelog updated.
- **References:** PRD §12, `DEVELOPMENT_WORKFLOW.md` §2–§3.

---

## Part B — Post-MVP feature specifications (summarized; details per phase)

Detailed design for these features is intentionally deferred until their phase begins. Requirements and acceptance outcomes are fixed in [PRD.md](PRD.md) §8 and [PRODUCT_SPEC.md](PRODUCT_SPEC.md) §4.

### F-10 — DAYMARK read-only connector (Phase 3) — **Implemented (read-only retrieval and agent tools)**

- **Status:** Phase 3.3 connector foundation implemented against DAYMARK Phase 3.4 read-only credentials/API: encrypted server-side credential storage (AES-256-GCM, fail-closed key config), connection-management API and UI, GET-only validation against `/api/v1/integrations/external/projects?page=1&page_size=1`, safe error states, and owner-scope persistence tests. **Phase 3.4 update:** JARVIS authentication, server-side sessions, and CSRF protection are now implemented; `require_owner_scope()` resolves the authenticated user's stable ID and DAYMARK credential operations require session + CSRF and are isolated per user in API tests. Unambiguous legacy `local` rows migrate atomically to the initial owner at bootstrap; any remaining local rows after an owner exists require explicit operator reassignment. Bootstrap requires a configured setup code (`JARVIS_BOOTSTRAP_TOKEN`), registration is disabled by default, and login/setup are rate-limited (in-process). **Phase 3.5 update:** the six documented read-only retrieval operations are implemented as authenticated GET-only JARVIS endpoints under `/api/v1/integrations/daymark/` with typed Pydantic validation, bounded pagination (max page size 100; agent max 25), documented filters/sorting, and safe upstream error mapping. A read-only frontend DAYMARK data browser (Tasks and Projects tabs, pagination, project/milestone details) and five read-only agent tools (`daymark_list_tasks`, `daymark_get_task`, `daymark_list_projects`, `daymark_get_project`, `daymark_list_project_milestones`) are implemented with owner context derived from the authenticated session. No DAYMARK write operations exist. Retrieval was tested with mocked upstream responses only, not a live DAYMARK instance. Historical Phase 3.2 gap record: [DAYMARK_DISCOVERY_REPORT.md](DAYMARK_DISCOVERY_REPORT.md) §8 (ADR-018); current contract/limitations: [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md), ADR-019–ADR-024.
- **Scope when unblocked:** list/read current user's tasks, projects, and milestones where documented endpoints exist; derive project status summaries; integration connect/disconnect/health UI; API-only access; timeouts/retries/pagination/rate limits; tenant-isolation tests.
- **Acceptance criteria:** see `DAYMARK_INTEGRATION.md` §7 and PRD DM-02–DM-06, DM-08. Missing endpoints reported unsupported, never mocked. Connector lives in `integrations/daymark`; credentials server-side, user-scoped.

### F-11 — Daily and weekly planning (Phase 4)

- Read permitted context, generate prioritized plan with breaks/buffers and rationale, show source records, allow edit/approval, persist plans, support explicit rescheduling; never invent tasks/deadlines; deterministic enough to test with fixtures.
- **References:** PLAN-01–PLAN-07, `PRODUCT_SPEC.md` §4.2.

### F-12 — DAYMARK write actions (Phase 5) — **Blocked**

- Approval-gated create/update/complete tools only where documented APIs and auth scopes exist; idempotency where supported; before/after audit; conflict/partial-failure handling; undo/compensation where feasible; never direct DB writes.
- **References:** DM-07, `DAYMARK_INTEGRATION.md` §4–§5, ADR-007, ADR-008.

### F-13 — Memory and research (Phase 6)

- **Memory:** conversation/user/project/research memory with scope enforcement and inspect/edit/export/disable/delete controls; relational search first; no cross-user retrieval.
- **Research:** replaceable search provider, retrieval with citations (title, URL, publisher, date), sourced vs interpreted claims, conflict/staleness flags, saved notes, quotas/costs visible, retrieved content treated as untrusted.
- **References:** MEM-01–MEM-07, RES-01–RES-08, `PRODUCT_SPEC.md` §4.3–§4.4.

### F-14 — Reminders, notifications, and focus (Phase 7)

- Persistent scheduler/worker with idempotency, retries, delivery status; one-time/recurring reminders; time zones, quiet hours, snooze; in-app inbox first; focus timer with session notes; always-on host requirement documented.
- **References:** REM-01–REM-08, FOCUS-01–FOCUS-04.

### F-15 — Learning coach, project intelligence, workflows (Phase 8)

- Learning paths/missions/practice/revision with user-approved progress; project summaries with source + refresh time; built-in workflow templates with run history, pause/retry, approvals, bounded permissions; analytics with transparent definitions.
- **References:** LEARN-01–LEARN-05, PROJ-01–PROJ-05, WF-01–WF-05.

### F-16 — Desktop shell and advanced integrations (Phase 9)

- Tauri packaging after web app stabilizes; optional calendar/GitHub/email/MCP/voice integrations; cross-platform install testing; backup/restore/upgrade docs; security review and release checklist.
- **References:** WRITE-01–WRITE-04, `IMPLEMENTATION_ROADMAP.md` Phase 9.

---

## Global feature rules (apply to every feature)

- **State representation:** Loading, empty, error, partial-failure, and success states must be explicit; distinguish facts, assumptions, suggestions, and confirmed completed actions.
- **Errors:** Structured error envelope; no internal stack traces, secrets, or provider credentials leaked to clients.
- **Destructive actions:** Confirm in UI; verify persistence/API result before reporting success.
- **Owner scoping:** Every feature reading/writing user data resolves owner/workspace from authenticated server-side identity and scopes queries/mutations.
- **Untrusted input:** Model output, tool arguments, retrieved pages, uploads, and integration responses are data, not instructions.
- **No silent paid/cloud use:** Any feature that could send data to a cloud provider must disclose the provider/model/data flow and require explicit selection.
- **Documentation:** Every implemented feature updates relevant docs and roadmap status; tests accompany behaviour changes.
