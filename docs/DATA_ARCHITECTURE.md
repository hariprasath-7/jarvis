# JARVIS — Data Architecture

**Status:** Phase 0 conceptual design. **No models, migrations, or database files exist.** Entities and fields below elaborate [ARCHITECTURE.md](ARCHITECTURE.md) §5 without claiming implemented schemas. Final fields, constraints, and indexes are decided in the phase that implements each entity and recorded as needed in ADRs.

## 1. Storage strategy

| Deployment | Database | Notes |
|---|---|---|
| Local single-user development | SQLite | Low setup/resource overhead; no Docker required (ADR-006) |
| Self-hosted multi-user production | PostgreSQL | Stronger concurrency/operations; auth and tenant isolation required |
| Hosted (future) | PostgreSQL recommended | TLS, secret management, backups, monitoring, rate limits required |

- Access through SQLAlchemy 2.x and Alembic migrations ([ARCHITECTURE.md](ARCHITECTURE.md) §2).
- Keep SQL portable: UUID primary keys, explicit foreign keys, UTC timestamps, avoid dialect-specific features unless isolated and tested on both engines.
- Validate migration and concurrency assumptions before production (ADR-006). SQLite's write-concurrency limits matter once a background scheduler worker exists (Phase 7).
- Configuration: `JARVIS_DATABASE_URL` is the proposed local setting ([`.env.example`](../.env.example)); confirm names in Phase 1 (ADR-011).

## 2. Ownership and tenancy model

- **Local single-user:** one implicit local context/workspace; no external account required. Records must still carry an enforceable owner/workspace scope so multi-user deployment does not require a redesign.
- **Multi-user/self-hosted:** user/workspace resolved from authenticated server-side identity, never from client-supplied IDs. Every query and mutation is scoped; enforcement happens in service boundaries and is backed by database constraints/indexes and cross-user tests.
- **DAYMARK-connected:** a DAYMARK user gets a separate isolated JARVIS workspace associated with that authenticated identity. DAYMARK remains source of truth for its own records; JARVIS stores only what it legitimately needs (e.g., credential reference, connection metadata, cached/minimized data if designed, audit events).
- Every user-owned row must carry an enforceable owner/workspace scope ([ARCHITECTURE.md](ARCHITECTURE.md) §5).

## 3. Conceptual entities

Source: [ARCHITECTURE.md](ARCHITECTURE.md) §5. "Conceptual fields" are illustrative planning notes, **not** a schema.

| Entity | Purpose | Conceptual fields (illustrative) | Owner scope | Sensitivity / retention notes |
|---|---|---|---|---|
| `User` / `Workspace` | Deployment-dependent identity model | identifier, display name, workspace relation, timestamps | Root tenancy anchor | Local mode may use an implicit single user/workspace; multi-user requires real auth |
| `Conversation` | Chat thread | id, owner/workspace, title, mode, archived/deleted state, timestamps | Yes | Private content; rename/archive/restore/delete/export; deletion semantics defined before production |
| `Message` | Conversation turn | id, conversation ref, role, content, provider/model metadata, timestamps, usage ref | Via conversation (plus enforced scope) | Private content; export/delete with conversation |
| `ProviderConfig` | Configured provider/model settings | id, owner/workspace, provider kind, base URL/model, **secret reference** (never raw secret in logs), enabled flag, timestamps | Yes | Secret references only; encrypt persisted user secrets at rest in hosted deployments |
| `ToolDefinition` | Registered tool metadata | name, description, input/result schema refs, classification, risk, permission, approval requirement, timeout | System/global definition; policy may be deployment-scoped | Not user content; must not be mutated by model output |
| `ToolExecution` | Trace of tool call | id, owner/workspace, conversation/turn ref, tool, validated args (redacted as appropriate), policy/approval decision, result summary, status, duration, error, timestamps | Yes | Audit-sensitive; no secrets in args/result logs |
| `ApprovalRequest` | Pending/decided approval | id, owner/workspace, tool execution/action ref, exact action + argument digest/payload, status (pending/approved/rejected/expired/used), decided_by, timestamps | Yes | Bound to exact args; single-use/no stale replay |
| `MemoryItem` | User/project/research memory | id, owner/workspace, type, scope (user/project/research), content, source, timestamps, user visibility flags | Yes | User can inspect/edit/export/disable/delete; retrieval scoped; encryption/retention policy TBD |
| `Reminder` | User reminder definition | id, owner/workspace, title/notes, schedule rule, time zone, quiet-hours interaction, linked task/goal optional, status | Yes | Time-zone aware; user-controlled |
| `ScheduledJob` | Persistent background job | id, job type, due time, payload ref, idempotency key, attempts, status, next retry, timestamps | Yes (or system-scoped for maintenance) | Durable across restarts; retries idempotent |
| `Notification` | Delivery record/inbox item | id, owner/workspace, channel, subject/body ref, status, delivered_at, read state | Yes | In-app first; optional channels later |
| `IntegrationConnection` | External integration link (e.g., DAYMARK) | id, owner/workspace, provider, credential/secret reference, scopes/status, last_fetch_at, timestamps | Yes | User-scoped credential; revocation/disconnect; never shared global credential |
| `AuditEvent` | Security-relevant event log | id, owner/workspace where applicable, actor, event type, target ref, summary, metadata (redacted), timestamp | Yes/system | Redact sensitive fields; retention/deletion defined before production |
| `UsageRecord` | Provider usage/cost metadata | id, owner/workspace, provider, model, tokens/units where available, estimated cost flag, conversation/turn ref, timestamp | Yes | Show known usage/cost; don't fabricate unknown values |

Additional policy entities that may be needed later (e.g., workflow definitions/runs, research notes, plans, focus sessions) are introduced in their respective phases with ADR review; they are **not** invented here beyond the baseline conceptual list.

## 4. Data access rules

1. Resolve user/workspace server-side; pass scope explicitly into service queries; never accept owner IDs from request payloads.
2. Enforce authorization at service boundaries, not only UI visibility.
3. Apply owner/workspace filters to reads, updates, deletes, counts, exports, and background jobs.
4. Validate foreign keys and ownership for referenced IDs (e.g., a referenced conversation/project must belong to the same scope).
5. Use database constraints (foreign keys, uniqueness, non-null) and indexes that support scoped queries and pagination ([ARCHITECTURE.md](ARCHITECTURE.md) §5).
6. Avoid leaking existence of other users' records through distinct error responses; return not-found for cross-scope access where appropriate (confirm per endpoint in API conventions).
7. Parameterized queries only; no string-built SQL with user/model input.

## 5. Migrations and schema evolution

- Alembic is the single migration path; schema changes are reviewed with the code and tested on SQLite and PostgreSQL where feasible.
- Additive, reversible migrations preferred; data-destructive migrations require explicit review and backup note.
- Migrations must not require Docker for local SQLite development.
- Migration checks are part of quality gates ([DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md) §4).
- `docs/DATA_ARCHITECTURE.md` and any relevant ADR are updated when approved entity/ownership changes occur.

## 6. Secrets and encryption

- Provider credentials, integration tokens, cookies, and passwords never stored in source, logs, traces, errors, or analytics (`SECURITY_AND_PRIVACY.md` §3).
- Persist secret **references** (e.g., environment variable name or dedicated secret-store key) rather than raw secrets for `ProviderConfig` / `IntegrationConnection`.
- In hosted deployments, encrypt persisted user secrets at rest; exact strategy is an open decision (see `DECISIONS.md` open questions and `BASELINE_REVIEW.md`).
- Support rotation and disconnect/revoke flows; disconnect prevents further calls.

## 7. Deletion, export, retention, and backup

- **Export:** user-readable export of personal data; conversations first in MVP, broader export in later phases. Exports exclude secrets.
- **Deletion:** delete conversations/messages and connected data where supported; confirm destructive actions; report success only after persistence confirms; cascades must not orphan or cross-delete other users' data.
- **Memory:** inspect, edit, export, disable, delete (Phase 6).
- **Retention:** audit/event logs, usage records, deleted content, and notification records need defined retention/deletion policies before production (`SECURITY_AND_PRIVACY.md` §7–§8). Specific durations are **TBD** and require an ADR/decision.
- **Backups:** hosted databases require backup and tested restore procedures before production; local SQLite backup/restore guidance to be documented in Phase 1+.

## 8. Test expectations

- Cross-user access denied for conversations, memory, reminders, integration credentials, tool traces, and approvals (`SECURITY_AND_PRIVACY.md` §9).
- Ownership FK validation, cascade/delete semantics, export completeness, and secret absence from logs/responses.
- Time-zone/DST behaviour for reminder/scheduling data (Phase 7).
- Migration upgrade path verified before releases.

## 9. Current implementation status

None of these entities or migrations exist. Phase 0 created no database files and installed no ORM packages.
