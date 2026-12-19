---
name: daymark-integration
description: Handle DAYMARK integration discovery, contract design, and API-only connector work for JARVIS, enforcing authentication, user isolation, and approval requirements. Use when discussing or working on DAYMARK APIs, credentials, read/write tools, or integration status (check current blocker first).
---

# DAYMARK Integration

## When to use

- Any request about connecting JARVIS to DAYMARK, syncing tasks/projects/milestones, DAYMARK credentials/auth, or DAYMARK tools.
- Updating discovery findings or integration contract/assumptions.
- Before implementing Phase 3 (read-only connector) or Phase 5 (approval-gated writes).

## Required documents to read

1. [docs/DAYMARK_INTEGRATION.md](../../../docs/DAYMARK_INTEGRATION.md) — normative boundary, discovery checklist, auth preferences, capability matrix, tool design, acceptance tests.
2. [docs/DAYMARK_DISCOVERY_REPORT.md](../../../docs/DAYMARK_DISCOVERY_REPORT.md) — verified current gaps (no auth/user ownership/tenant isolation) and prerequisites.
3. [docs/PRD.md](../../../docs/PRD.md) §8.13 — DM-01..DM-08 requirements and blocker.
4. [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) §2–§4, §7 and [docs/THREAT_MODEL.md](../../../docs/THREAT_MODEL.md) T-14, T-15 — cross-user DAYMARK access, direct DB prohibition.
5. [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md) §3 "Integration adapters" and [docs/COMPONENT_BOUNDARIES.md](../../../docs/COMPONENT_BOUNDARIES.md) §2.
6. [docs/IMPLEMENTATION_ROADMAP.md](../../../docs/IMPLEMENTATION_ROADMAP.md) Phases 3 and 5; [docs/TECH_STACK.md](../../../docs/TECH_STACK.md) for HTTP client compatibility.
7. Current DAYMARK code read-only if needed for discovery; never read `.env` or modify anything under `D:\daymark`.

## Workflow

1. Check the blocker first: unless the DAYMARK repository now has authentication, a user model, per-user ownership enforcement, user-scoped credential issuance/revocation, and cross-user authorization tests, **do not implement the connector**. Update/discover facts read-only and report what is missing.
2. For discovery, inspect DAYMARK routes, auth dependencies/middleware, models/migrations for owner fields, API docs, CORS/deployment, tests, and rate limits. Record verified facts with commit reference and date in `DAYMARK_DISCOVERY_REPORT.md`; mark unknowns explicitly. Do not read `.env`; avoid calling mutating endpoints.
3. For contract design, specify only documented capabilities: auth flow (OAuth/OIDC-style preferred, or scoped revocable integration token, or server-to-server binding each request to user), scopes, endpoints, pagination/errors/rate limits, DTO mapping, unsupported-capability behavior. Never assume endpoints exist.
4. When unblocked and approved: implement inside `backend/app/integrations/daymark` using HTTP APIs only; derive identity from authenticated JARVIS session; use the user's linked credential per request; never a global credential; validate IDs/payloads; handle timeouts, retries, pagination, rate limits, expired credentials; treat responses as untrusted; return minimal normalized data; audit without secrets.
5. Register read-only tools first (`daymark_list_my_tasks`, `daymark_get_task`, `daymark_list_my_projects`, `daymark_get_project`, `daymark_list_project_milestones` — baseline proposed names) with metadata/policy/audit via agent runtime skill. Writes (Phase 5) require documented write endpoints + scopes, exact-argument approvals, idempotency where supported, before/after audit, conflict/partial-failure handling, verified results.
6. Add connection UX/status/last-fetch/disconnect-revocation; add tests with fake HTTP transport: cross-user denial, expired credential, pagination, rate limits, disconnect stops calls, missing endpoints unsupported, no direct DB access, read-only mode blocks writes.
7. Update docs (`DAYMARK_DISCOVERY_REPORT.md`, roadmap status, changelog); run docs and code checks; report exact results.

## Constraints and safety rules

- Never access DAYMARK's PostgreSQL database or connect directly; API only (ADR-007).
- Never use one global DAYMARK credential for multiple users or filter after fetching.
- Never modify `D:\daymark` or call its `.env`/secrets. No live writes in discovery.
- JARVIS must work without DAYMARK; DAYMARK remains source of truth; missing APIs are reported unsupported, never mocked.
- Missing DAYMARK auth is a hard prerequisite, not something to work around or simulate.
- Do not install dependencies, commit, or push without approval.

## Verification checklist

- [ ] Prerequisite/blocker status verified and stated clearly.
- [ ] Contract uses only documented endpoints/auth; unknown assumptions flagged.
- [ ] Identity derived from JARVIS session; user-scoped credential; no DB access/global credential/secrets in logs.
- [ ] Pagination/timeouts/rate limits/expired credentials/unsupported capabilities handled and tested with fakes.
- [ ] Read-only vs write approval gates enforced; write results verified and audited.
- [ ] Docs/roadmap/changelog updated; `scripts/check_docs.py` passes; code checks reported truthfully.

## Expected deliverables

- Updated discovery/contract documentation, or (when unblocked and approved) connector/tool implementation with fake-transport tests and verification results.
- Explicit list of prerequisites, unknowns, pending decisions, and anything not implemented due to the blocker.
