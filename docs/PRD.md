# JARVIS — Product Requirements Document (PRD)

**Status:** Phase 0 baseline-aligned draft — no implementation exists.
**Last updated:** 2026-12-18
**Normative baseline:** [PRODUCT_SPEC.md](PRODUCT_SPEC.md), [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md), [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md), [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md), and the original entries in [DECISIONS.md](DECISIONS.md).

This PRD elaborates the baseline without replacing it. If this document and a baseline document disagree, the baseline governs until the difference is recorded and approved in [BASELINE_REVIEW.md](BASELINE_REVIEW.md). Proposed baseline amendments are tracked there.

## 1. Document control

| Item | Value |
|---|---|
| Product | JARVIS |
| Version | Phase 0 draft (pre-0.1.0) |
| Owner | Project maintainer |
| Sources of truth | Baseline docs in `docs/`; decisions in `docs/DECISIONS.md` |
| Related docs | [FEATURE_SPECIFICATIONS.md](FEATURE_SPECIFICATIONS.md), [COMPONENT_BOUNDARIES.md](COMPONENT_BOUNDARIES.md), [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md), [API_CONVENTIONS.md](API_CONVENTIONS.md), [THREAT_MODEL.md](THREAT_MODEL.md), [TESTING_STRATEGY.md](TESTING_STRATEGY.md), [RELEASE_STRATEGY.md](RELEASE_STRATEGY.md) |
| Implementation status | None — Phase 0 documentation and agent workspace only |

## 2. Product summary

JARVIS is a free-first, local-first, open-source, self-hostable personal AI assistant and productivity platform. It combines conversational AI with practical productivity capabilities so a user can understand what matters, decide what to do next, gather reliable information grounded in live sources, remember useful context, and carry out approved actions.

JARVIS is **not** merely a ChatGPT-style chat interface. Its differentiator is a dependable personal assistant runtime with bounded tools, reviewable memory, scheduling, integrations, explicit permissions, approvals, and an action history.

It must work independently without DAYMARK and be useful to developers who want to fork, configure, extend, and self-host it.

## 3. Problem statement

1. **Fragmented personal productivity.** Tasks, notes, calendars, research, and learning live in disconnected tools; an assistant that cannot see permitted context cannot help plan realistically.
2. **Privacy and cost anxiety.** Users are asked to send private context to paid cloud services with unclear data handling and usage costs.
3. **Unsafe automation.** General-purpose agents can take consequential actions without visible limits, approvals, or reliable confirmation of outcomes.
4. **Chat-only limitations.** Many assistants answer questions but cannot maintain durable, user-controlled memory, cite live sources, schedule reminders, or verify that an action actually happened.
5. **Vendor lock-in for productivity data.** DAYMARK users and self-hosters need an independent assistant layer that accesses data through authenticated APIs rather than database coupling.

## 4. Target users and jobs to be done

From [PRODUCT_SPEC.md](PRODUCT_SPEC.md) §2:

| User group | Primary jobs to be done | MVP relevance |
|---|---|---|
| Individuals wanting a personal AI assistant | Converse privately, get help planning and remembering context | Primary (chat) |
| Students and self-learners | Structured explanations, learning paths, revision (later phases) | Later (Phase 8) |
| Developers | Research, writing, workflow assistance, optional dev tools | Primary for chat/research; dev tools later |
| DAYMARK users | AI layer over their own tasks, projects, and milestones via authenticated APIs | Blocked until DAYMARK has auth (Phase 3+) |
| Self-hosters and open-source contributors | Install, configure, extend, self-host; contribute safely | Primary (foundation, docs, tests) |

There is no public multi-tenant hosted SaaS in MVP ([PRODUCT_SPEC.md](PRODUCT_SPEC.md) §8), but any multi-user deployment must isolate data by authenticated user/workspace.

## 5. Goals, non-goals, and success measures

### 5.1 Goals

- A new contributor can install and run JARVIS locally using documented steps.
- A user can chat with a local Ollama model without any paid API key, with streaming and persistent conversations.
- Cloud providers are optional, explicit, and never silently substituted for local inference.
- The assistant runtime is bounded, inspectable, and safe: validated tool calls, approvals, limits, traces, and verified outcomes.
- Users control their data: export, delete, inspect/edit/disable memory, disconnect integrations.
- The architecture stays modular and self-hostable (modular monolith, SQLite local, PostgreSQL multi-user).
- Documentation, tests, and security practices evolve with implementation.

### 5.2 Non-goals

**Product-level non-goals (all releases unless re-approved):**

- Mandatory subscription, paid API, or hosted JARVIS account for core local use.
- Direct database access to DAYMARK.
- Unrestricted autonomous operation or unrestricted computer/shell control.
- Silent provider substitution that changes cost or privacy characteristics.
- Duplicating another platform's learning records without an explicit sync design.

**MVP non-goals** (from [PRODUCT_SPEC.md](PRODUCT_SPEC.md) §8):

- Full DAYMARK write integration (also no read connector until DAYMARK auth exists).
- Unrestricted desktop/computer control.
- Multi-agent orchestration.
- Complex visual workflow builder.
- Voice calling.
- Calendar/email integrations.
- Public multi-tenant hosted SaaS.
- Automatic background actions with broad permissions.

### 5.3 Success measures

Aligned with [PRODUCT_SPEC.md](PRODUCT_SPEC.md) §9:

- Documented local install succeeds from a clean environment.
- Local chat works with no cloud API key; conversations survive restart.
- Provider outage yields a clear, recoverable error; no false "success" messages.
- Cross-user access tests pass in any multi-user deployment.
- Tool calls are validated, permission-checked, and logged; writes require approval.
- Core tests run in CI on declared supported platforms.

## 6. Product principles

### 6.1 Foundational requirements (Phase 0 brief)

1. Open source and self-hostable.
2. Local-first AI using Ollama.
3. Optional cloud AI through user-provided credentials or explicitly configured providers.
4. Never silently switch from local inference to paid cloud inference.
5. No mandatory subscription or paid API for the core local experience.
6. Privacy, security, transparency, and user control.
7. Modular architecture with clear boundaries.
8. A bounded agent runtime with tool permissions, approvals, and execution limits.
9. DAYMARK integration through authenticated APIs only.
10. No direct access to DAYMARK's database.
11. Strict isolation of user data in any multi-user deployment.
12. Documentation and tests must evolve with implementation.

### 6.2 Baseline product principles

The baseline adds these complementary principles ([README.md](README.md), [PRODUCT_SPEC.md](PRODUCT_SPEC.md) §3):

- Free-first core; BYO cloud keys are optional and provider billing belongs to the user; search/email/calendar/hosting providers may impose their own limits/costs. Disclose provider, model, and known usage/cost information.
- Useful without DAYMARK; data owned by the user with clear export/deletion/retention controls.
- Human control: explicit permissions and approvals for consequential actions.
- Reliable over impressive: verify tool results, persist jobs, log actions, recover from failures.
- Distinguish facts, assumptions, suggestions, and completed actions; never claim an action succeeded until confirmed.

Terminology note: "free-first" (baseline) and "local-first" (Phase 0 brief) are used together and are compatible: no mandatory paid core, with local inference as a genuine first-class mode.

## 7. Operating modes

From [PRODUCT_SPEC.md](PRODUCT_SPEC.md) §5. Modes must be visible in the UI; unrestricted autonomous operation is excluded from MVP.

| Mode | Behaviour |
|---|---|
| Chat | Answer and discuss; no external writes |
| Plan | Read permitted context and propose a plan; do not apply changes |
| Assist | Execute explicitly approved actions |
| Automation | Run narrowly configured workflows within granted permissions |

## 8. Functional requirements

Priority values: **MVP** (v0.1.0 target per baseline), **Post-MVP** (later roadmap phase), **Conditional** (depends on external prerequisite such as DAYMARK authentication). Roadmap phase references come from [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md).

### 8.1 Provider and inference

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| PROV-01 | Provide Ollama chat with streaming as the first-class local provider. | MVP | 1 |
| PROV-02 | Provide at least one optional cloud-provider adapter behind the same internal interface. Cloud is used only when explicitly configured/selected. | MVP | 1 |
| PROV-03 | Display active provider, model, and known usage/cost information; show provider health/status. | MVP | 1 |
| PROV-04 | Never silently switch from local to cloud inference or between providers with different cost/privacy characteristics. Provider failures surface as clear errors. | MVP | 1 |
| PROV-05 | Define provider interface for model listing/selection where supported, chat completion, streaming, tool-call representation where supported, health checks, usage metadata when available. | MVP | 1 |
| PROV-06 | Support configurable Ollama base URL via environment/configuration; never hardcode machine-specific paths or model names. | MVP | 1 |
| PROV-07 | Support cancellation and timeouts for provider calls. | MVP | 1 |
| PROV-08 | Keep provider secrets server-side; persist only secret references and never log raw secrets. | MVP | 1 |

### 8.2 Assistant chat

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| CHAT-01 | Persistent conversations and message history across restarts. | MVP | 1 |
| CHAT-02 | Streaming responses via Server-Sent Events. | MVP | 1 |
| CHAT-03 | Context-aware follow-up within a conversation. | MVP | 1 |
| CHAT-04 | Conversation rename, archive, delete, and export. | MVP | 1 |
| CHAT-05 | Clear, recoverable errors when a provider is offline, misconfigured, or unavailable; preserve user input. | MVP | 1 |
| CHAT-06 | Visible active mode; mode is Chat by default. | MVP | 1 |
| CHAT-07 | Export and delete local conversation data. | MVP | 1 |
| CHAT-08 | The assistant distinguishes facts, assumptions, suggestions, and completed actions in responses where applicable. | MVP (prompt/runtime policy) | 1–2 |

### 8.3 Agent runtime, tools, approvals, and activity

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| AGENT-01 | Bounded execution loop: max tool calls per turn, wall-clock timeout, cancellation, loop/repeated-call detection, token budget. | MVP (foundation); full limits Phase 2 | 2 |
| AGENT-02 | Tool registry with stable name/description, strict JSON/Pydantic input schema, read/write classification, required permission, risk level, approval requirement, execution timeout, result schema, audit metadata. | MVP (read-only example tool) | 2 |
| AGENT-03 | Reject invalid or malformed tool arguments. | MVP | 2 |
| AGENT-04 | Read-only tools first; write/external-side-effect tools require explicit approval bound to exact action and arguments; re-check authorization at execution time; stale approvals cannot be replayed. | MVP (approval foundation); enforced fully Phase 2 | 2 |
| AGENT-05 | Every tool execution is traceable (actor, timestamp, tool, target, approval, result, failure) without logging secrets. | MVP (event log foundation) | 2 |
| AGENT-06 | Verify tool results before telling the user an action completed; never invent success. | MVP | 2 |
| AGENT-07 | Treat model output, tool arguments, retrieved content, uploads, and integration responses as untrusted; they cannot change policy or grant permissions. | MVP | 1–2 |
| AGENT-08 | Basic activity/action history UI/API showing agent actions and outcomes. | MVP (basic surface) | 1–2 |
| AGENT-09 | Provide cancellation and timeout controls for running agent work. | MVP | 2 |
| AGENT-10 | No unrestricted Python execution, shell, filesystem, or browser access in default configuration. | MVP | 2 |

### 8.4 Daily and weekly planning

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| PLAN-01 | Read goals, tasks, deadlines, milestones, estimated effort, and availability from connected sources. | Post-MVP | 4 |
| PLAN-02 | Suggest priorities and a realistic schedule with breaks and buffers. | Post-MVP | 4 |
| PLAN-03 | Explain why items were prioritized; show source records. | Post-MVP | 4 |
| PLAN-04 | Let users review and edit a plan before applying/saving. | Post-MVP | 4 |
| PLAN-05 | Reschedule based on completion, delays, and changed availability; rescheduling is explicit and reversible where possible. | Post-MVP | 4 |
| PLAN-06 | Never invent task details or claim a plan was saved unless persistence succeeds. | Post-MVP | 4 |
| PLAN-07 | Label duration estimates clearly as estimates. | Post-MVP | 4 |

### 8.5 Research assistant

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| RES-01 | Search the web through a replaceable search-provider interface; one initial provider. | Post-MVP | 6 |
| RES-02 | Retrieve and summarize relevant sources with title, URL, publisher/domain, and date when available. | Post-MVP | 6 |
| RES-03 | Distinguish sourced claims from model-generated interpretation; link claims to sources. | Post-MVP | 6 |
| RES-04 | Identify conflicting or stale information. | Post-MVP | 6 |
| RES-05 | Save research notes and optionally create follow-up tasks. | Post-MVP | 6 |
| RES-06 | Respect provider terms, rate limits, and robots/access restrictions; make quotas/costs visible. | Post-MVP | 6 |
| RES-07 | Treat retrieved web content as untrusted data that cannot override policy or permissions. | Post-MVP | 6 |
| RES-08 | Cite retrieval timestamps and source URLs; store citations with research notes. | Post-MVP | 6 |

### 8.6 Memory

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| MEM-01 | Conversation context (short-lived). | MVP (conversation context) | 1 |
| MEM-02 | User memory: explicitly reviewable preferences, goals, durable facts. | Post-MVP | 6 |
| MEM-03 | Project memory scoped to a project/workspace. | Post-MVP | 6 |
| MEM-04 | Research memory: saved notes and source references. | Post-MVP | 6 |
| MEM-05 | User controls to inspect, edit, export, disable, and delete memory; disable optional memory. | Post-MVP | 6 |
| MEM-06 | Memory retrieval scoped to authenticated user and relevant workspace; no cross-user retrieval. | Post-MVP (and NFR for all) | 6 |
| MEM-07 | Begin with relational search and simple relevance filtering; add embeddings/vector search only after a real retrieval need and evaluation set exist. | Post-MVP | 6 |

### 8.7 Reminders and notifications

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| REM-01 | One-time and recurring reminders; due-date and overdue reminders. | Post-MVP | 7 |
| REM-02 | Snooze, dismiss, complete, and quiet hours. | Post-MVP | 7 |
| REM-03 | Time-zone-aware scheduling (including DST behaviour). | Post-MVP | 7 |
| REM-04 | Persistent backend scheduled jobs with worker claiming, retries, idempotency, and delivery status. | Post-MVP | 7 |
| REM-05 | In-app notification inbox first; browser/desktop push and email optional later channels. | Post-MVP | 7 |
| REM-06 | Explain that self-hosted reminders require the host to be running. | Post-MVP | 7 |
| REM-07 | Jobs survive restart; duplicate delivery controlled; delivery failures visible and retried safely. | Post-MVP | 7 |
| REM-08 | Do not rely on browser timers or in-memory-only schedules. | Post-MVP | 7 |

### 8.8 Focus and work sessions

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| FOCUS-01 | Focus timer with configurable work/break intervals. | Post-MVP | 7 |
| FOCUS-02 | Link a session to a task or goal. | Post-MVP | 7 |
| FOCUS-03 | Session notes and completion summary. | Post-MVP | 7 |
| FOCUS-04 | User-controlled tracking only; no invasive monitoring. | Post-MVP | 7 |

### 8.9 Learning coach

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| LEARN-01 | Learning paths and daily missions. | Post-MVP | 8 |
| LEARN-02 | Explanations, practice questions, quizzes, and revision prompts. | Post-MVP | 8 |
| LEARN-03 | Track user-approved progress and weak areas. | Post-MVP | 8 |
| LEARN-04 | Optional integration with DAYMARK learning structures only when supported by APIs. | Post-MVP | 8 |
| LEARN-05 | Do not duplicate another platform's learning records without an explicit sync design. | Post-MVP | 8 |

### 8.10 Project intelligence

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| PROJ-01 | Summarize project status from connected, authorized data. | Post-MVP | 8 |
| PROJ-02 | Identify blocked, overdue, or dependency-constrained work. | Post-MVP | 8 |
| PROJ-03 | Suggest next actions and surface workload conflicts. | Post-MVP | 8 |
| PROJ-04 | Show source data and last refresh time. | Post-MVP | 8 |
| PROJ-05 | Present estimates/predictions as estimates, not facts. | Post-MVP | 8 |

### 8.11 Workflow automation

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| WF-01 | Trigger / condition / action workflows with small built-in workflow templates before any visual builder. | Post-MVP | 8 |
| WF-02 | Examples: morning briefing, weekly review, overdue-task digest. | Post-MVP | 8 |
| WF-03 | Run history, failure visibility, retries, pause controls. | Post-MVP | 8 |
| WF-04 | Approval gates for writes and external side effects. | Post-MVP | 8 |
| WF-05 | Automations have bounded permissions and can be paused/inspected by the user. | Post-MVP | 8 |

### 8.12 Writing and developer assistance

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| WRITE-01 | Draft emails, notes, reports, project updates, and task descriptions. | Post-MVP | 8–9 |
| WRITE-02 | Optional GitHub and development-tool integrations. | Post-MVP | 9 |
| WRITE-03 | Terminal, file-system, and computer actions are high-risk capabilities: separately permissioned, sandboxed where possible, approval-gated, and never default-enabled. | Post-MVP | 9 |
| WRITE-04 | Optional calendar, email, and MCP integrations only after core runtime, data model, permissions, and tests are stable. | Post-MVP | 9 |

### 8.13 DAYMARK integration

Baseline contract: [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md). Verified readiness: [DAYMARK_DISCOVERY_REPORT.md](DAYMARK_DISCOVERY_REPORT.md).

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| DM-01 | JARVIS works fully without DAYMARK; connection is explicit and optional. | MVP (independence) | 1 |
| DM-02 | Access DAYMARK only through authenticated HTTP APIs; never its database; never modify DAYMARK. | Conditional | 3 |
| DM-03 | Read the current user's tasks, projects, and milestones where supported endpoints exist; derive project summaries. | Conditional | 3 |
| DM-04 | Integration identity derives from the authenticated JARVIS session; use user-scoped DAYMARK credential; never use one global credential for all users. | Conditional | 3 |
| DM-05 | Show connected account, connection health, last fetch time, requested permissions; support disconnect/revocation. | Conditional | 3 |
| DM-06 | Handle pagination, timeouts, rate limits, and expired credentials; surface validation errors accurately; report missing endpoints as unsupported, not mocked. | Conditional | 3 |
| DM-07 | Approved write tools (create/update/complete/reschedule where API supports) with confirmation, idempotency where supported, before/after audit, conflict handling, and verified results. | Conditional | 5 |
| DM-08 | Prevent User A from accessing User B's DAYMARK data through JARVIS; missing DAYMARK auth is a blocking prerequisite, not something JARVIS works around. | Conditional | 3 |

**Current blocker:** DAYMARK has no authentication, user model, or per-user ownership enforcement at the inspected commit. DM-03 onward cannot be implemented compliantly yet.

### 8.14 Privacy and data controls

| ID | Requirement | Priority | Phase |
|---|---|---|---|
| PRIV-01 | Export personal data (conversations first in MVP; broader data later). | MVP (conversations) | 1 |
| PRIV-02 | Delete conversations and connected data where supported. | MVP (conversations) | 1 |
| PRIV-03 | Inspect/edit/delete memory; disconnect integrations and revoke credentials. | Post-MVP | 6 |
| PRIV-04 | Disable optional memory or telemetry; no telemetry required for local use. | MVP (no mandatory telemetry) | 1 |
| PRIV-05 | Explain which data is sent to local vs cloud providers before/while using cloud. | MVP | 1 |
| PRIV-06 | Do not send private DAYMARK context to a cloud model unless the user selected that provider and the flow is disclosed; minimize context. | Conditional | 3+ |
| PRIV-07 | Resolve owner/workspace from authenticated server-side identity; never trust client-supplied owner IDs. | MVP (architecture requirement) | 1+ |

## 9. Non-functional requirements

| ID | Category | Requirement | Verification |
|---|---|---|---|
| NFR-SEC-01 | Security | Every user-owned row and query is scoped to the authenticated owner/workspace; authorization enforced at service boundaries. | Cross-user isolation tests in CI |
| NFR-SEC-02 | Security | Secrets never in source control, logs, traces, error messages, or frontend bundles. `.env` ignored; `.env.example` placeholders only. | Secret scan, log tests |
| NFR-SEC-03 | Security | Consequential tool actions require exact-argument approval and re-check; audit record retained. | Security tests |
| NFR-SEC-04 | Security | Prompt-injection content from web/tools/documents cannot alter policy or permissions. | Injection test fixtures |
| NFR-REL-01 | Reliability | Conversations persist across restarts; scheduled jobs survive restart (later). | Integration tests |
| NFR-REL-02 | Reliability | Failures produce clear, recoverable errors; no write reported successful without confirmation. | Failure-path tests |
| NFR-PERF-01 | Performance | Local development runs comfortably on the developer machine (8 GB RAM, 4 GB VRAM) with small Ollama models; no heavy mandatory services. | Manual measurement; resource notes |
| NFR-PERF-02 | Performance | Streaming begins promptly and supports cancellation; tool calls/research bound by explicit timeouts. | Integration tests |
| NFR-PORT-01 | Portability | Self-hostable with documented configuration; SQLite local and PostgreSQL multi-user via SQLAlchemy/Alembic; Docker optional (not required for local dev). | Setup verification |
| NFR-PRIV-01 | Privacy | Local-only mode sends no conversation data to cloud providers. No silent provider switch. | Configuration tests, UI/provider state checks |
| NFR-A11Y-01 | Accessibility | Critical flows (chat, settings, approvals, error states) use semantic, keyboard-accessible UI with visible mode/provider state. | Component/accessibility checks |
| NFR-OBS-01 | Observability | Action/event logs for security-relevant events; redact sensitive fields; usage metadata when available. | Log redaction tests |
| NFR-MAIN-01 | Maintainability | Modular monolith boundaries, typed contracts, migrations, docs and tests updated with changes, ADRs for major changes. | Review checklist |
| NFR-I18N-01 | Time/Locale | Store timestamps in UTC; convert to local time for display; time-zone-aware reminders; date-only fields `YYYY-MM-DD`. | Tests |

## 10. Key user journeys

All journeys describe intended behaviour; **none is implemented yet**. Feature-level acceptance criteria are in [FEATURE_SPECIFICATIONS.md](FEATURE_SPECIFICATIONS.md).

### J1 — First local chat (MVP, Phase 1)

1. User installs dependencies following documented steps (no Docker required) and configures Ollama URL/model in `.env`.
2. App shows active provider `Ollama`, selected model, and health status.
3. User creates a conversation, sends a message, and sees streamed output.
4. Conversation persists after restart and can be renamed, archived, restored, exported, or deleted.
5. **Success:** works with no cloud API key; provider/model visible; no data sent to cloud.

### J2 — Provider offline or misconfigured (MVP, Phase 1)

1. Ollama is stopped or the model is missing; or a cloud key is invalid.
2. User sends a message; app shows a specific, recoverable error, preserves input, and never silently switches providers.
3. **Success:** no fabricated answer; no fallback to a paid provider; retry works after configuration is fixed.

### J3 — Optional cloud provider selection (MVP, Phase 1)

1. User explicitly adds a cloud provider credential and selects the provider/model.
2. UI discloses provider, model, and known usage/cost information before/while in use.
3. Switching back to local is one explicit action; local mode never calls cloud.
4. **Success:** provider choice is visible and explicit; secrets stay server-side.

### J4 — Read-only tool use (MVP foundation, Phase 2)

1. In Chat or Assist mode, the model proposes a read-only tool call.
2. Runtime validates arguments against the tool schema, checks permission/risk, executes with timeout, verifies result, and logs a trace.
3. Invalid arguments or loops are rejected; step/time limits terminate runaway execution.
4. **Success:** every call traceable; no write tool exists yet or writes require approval.

### J5 — Approval-gated write (Phase 2 foundation / Phase 5 DAYMARK)

1. A write-capable tool proposes an action; UI shows tool, target, and arguments.
2. User approves or rejects. Approval is bound to exact arguments and re-checked at execution.
3. Result is verified and recorded with before/after details where applicable; failures are reported accurately.
4. **Success:** no write occurs without valid approval; replayed/stale approvals are denied.

### J6 — DAYMARK read-only connection (Phase 3, currently blocked)

1. Prerequisite: DAYMARK implements authentication, per-user ownership, and user-scoped API credentials/revocation.
2. User explicitly connects DAYMARK; JARVIS explains requested scopes; shows health, last fetch, and allows disconnect.
3. User asks for task/project/milestone summaries; JARVIS calls DAYMARK APIs with the user's credential, returns minimal normalized data with source and refresh time.
4. **Success:** User A cannot access User B's data; missing endpoints reported unsupported; no direct database access.

**Phase 4 independence:** Daily planning (J7) can proceed using local or user-entered data while DAYMARK integration remains blocked; JARVIS must not depend on DAYMARK availability.

### J7 — Planning a day (Phase 4)

1. User sets availability/preferences and asks for a plan from connected data.
2. JARVIS proposes priorities, schedule with breaks/buffers, reasons, and sources; estimates labelled.
3. User edits and approves before anything is saved/applied.
4. **Success:** no invented tasks; rescheduling explicit and reversible where possible.

### J8 — Research with citations (Phase 6)

1. User asks a research question; JARVIS searches via configured search provider, retrieves sources, and summarizes with title/URL/publisher/date.
2. Retrieved content is treated as untrusted; claims are linked to sources, conflicting/stale info flagged.
3. User can save research notes and review provider quotas/costs.
4. **Success:** sourced claims distinguishable from interpretation; citations stored.

### J9 — Memory control (Phase 6)

1. JARVIS proposes or stores memory items scoped to user/project; user can inspect, edit, disable, export, and delete them.
2. Retrieval only returns memory for the authenticated user and relevant workspace.
3. **Success:** user controls are functional; no cross-user memory retrieval.

### J10 — Reminder delivery (Phase 7)

1. User creates a time-zone-aware recurring reminder; backend persists a scheduled job.
2. Host running an due job delivers to in-app inbox; retries are idempotent; failures visible.
3. **Success:** jobs survive restart; duplicate delivery controlled; self-hosted always-on limitation documented.

## 11. Constraints and assumptions

### Constraints

- Development machine: Windows 10, Python 3.14.6, Node 24.18.0, npm 11.16.0, uv 0.5.9, Git 2.54.0, Docker 29.7.2, Ollama 0.40.14; 8 GB RAM; GTX 1650 Max-Q 4 GB VRAM ([ENVIRONMENT_REPORT.md](ENVIRONMENT_REPORT.md)).
- Avoid resource-heavy services; Docker must not be required for initial local development.
- Initial architecture is a modular monolith: React + TypeScript + Vite frontend, Python + FastAPI backend, SQLAlchemy + Alembic, SQLite local, PostgreSQL for multi-user production, REST + SSE, Pytest + Vitest, Tauri later ([ARCHITECTURE.md](ARCHITECTURE.md)).
- Port 8000 is occupied by a running DAYMARK service on the development machine; JARVIS port selection is proposed in ADR-012.
- No license finalized; no application code yet; no commits yet (status as of 2026-12-18).

### Assumptions (unverified)

- DAYMARK's authentication, authorization, API contracts, and ownership model will be implemented before JARVIS integration; current inspection found them absent ([DAYMARK_DISCOVERY_REPORT.md](DAYMARK_DISCOVERY_REPORT.md)).
- The first cloud provider adapter and first web search provider are not selected ([DECISIONS.md](DECISIONS.md) open questions).
- Python 3.14.6 and Node 24.18.0 are acceptable for Phase 1; exact pins must be verified with `uv lock` / `npm install` in Phase 1 ([TECH_STACK.md](TECH_STACK.md)).
- A permissive open-source license (Apache-2.0 candidate) will be approved before public release.

## 12. Release acceptance criteria for v0.1.0 (MVP)

Derived from [README.md](README.md), [PRODUCT_SPEC.md](PRODUCT_SPEC.md) §8–§9, and [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) Phases 1–2:

**Scope interpretation (Phase 0.1):** `v0.1.0` follows the `PRODUCT_SPEC.md` §8 MVP scope, which includes the basic read-only tool registry and action-log foundation (Phase 1 + Phase 2 foundation). The shorter initial-release summary in baseline `docs/README.md` is treated as non-exhaustive; see [BASELINE_REVIEW.md](BASELINE_REVIEW.md) and [RELEASE_STRATEGY.md](RELEASE_STRATEGY.md). Pending human confirmation.

- [ ] New contributor can install and run locally using documented steps; no Docker required.
- [ ] Configure Ollama (and optionally a cloud provider) explicitly; local mode works with no paid key.
- [ ] Persistent conversations, streaming output, rename, archive, restore, delete, export.
- [ ] Provider/model/health shown; provider errors are clear and recoverable; no silent fallback.
- [ ] Basic tool registry with a read-only example tool; schema validation; bounded loop/timeouts; traces.
- [ ] Action/event logging foundation; no secrets in logs.
- [ ] Export/delete controls for local conversation data.
- [ ] Automated tests pass in CI (backend and frontend when added), including security baseline where applicable.
- [ ] Setup documentation complete; license decision approved and `LICENSE` added before public release.

## 13. Requirement traceability

| PRD area | Baseline source |
|---|---|
| Product definition, users, principles | `PRODUCT_SPEC.md` §1–§3, §7; `README.md` product principles |
| Capabilities | `PRODUCT_SPEC.md` §4.1–§4.10 |
| Modes, DAYMARK relationship | `PRODUCT_SPEC.md` §5–§6 |
| MVP scope | `PRODUCT_SPEC.md` §8 |
| Success criteria | `PRODUCT_SPEC.md` §9 |
| Architecture, stack, components, API shape, data entities | `ARCHITECTURE.md` §1–§7 |
| Security and privacy | `SECURITY_AND_PRIVACY.md` §1–§9 |
| DAYMARK contract | `DAYMARK_INTEGRATION.md` §1–§7 |
| Phases and sequencing | `IMPLEMENTATION_ROADMAP.md` |
| Phase 0 findings | `ENVIRONMENT_REPORT.md`, `DAYMARK_DISCOVERY_REPORT.md`, `TECH_STACK.md` |

## 14. Open decisions

See [BASELINE_REVIEW.md](BASELINE_REVIEW.md) §4 and [DECISIONS.md](DECISIONS.md) "Open questions". Highlights: license choice; first cloud provider; first search provider; JARVIS API port; DAYMARK authentication prerequisites; external skill installation (none installed); secret encryption strategy for hosted deployment; supported OS matrix.
