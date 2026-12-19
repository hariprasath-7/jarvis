# JARVIS — API Conventions

**Status:** Phase 0 proposal. No JARVIS API endpoint is implemented. The illustrative route list in [ARCHITECTURE.md](ARCHITECTURE.md) §6 is a proposal; names, payloads, and versioning are confirmed during implementation. This document sets conventions so future phases stay consistent.

Related: [ARCHITECTURE.md](ARCHITECTURE.md) §6–§7, [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md), [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md), [THREAT_MODEL.md](THREAT_MODEL.md).

## 1. General conventions

- **Base path:** `/api/v1`. Breaking changes require a new version path; additive changes stay within v1.
- **Format:** JSON request/response bodies; UTF-8. Timestamps are ISO 8601 UTC (`2026-12-18T06:30:00Z`); date-only fields use `YYYY-MM-DD`; clients convert to local time for display only.
- **IDs:** UUIDs for domain records; do not expose sequential IDs where avoidable.
- **OpenAPI:** FastAPI-generated schema is the contract artifact; docs/examples kept in sync with behaviour.
- **Validation:** Pydantic v2 models separate from SQLAlchemy ORM models. Request validation failures return `422` in the standard error envelope.
- **No secrets:** credentials, tokens, cookies, raw provider keys, and secret references are never returned in responses, echoed in errors, placed in URLs/query strings, or written to logs.
- **Auth:** every route requires the deployment's authentication model. Local single-user still passes through the same authorization boundary so identity/scope resolution is not bypassable. Multi-user resolves user/workspace server-side from the authenticated session; owner IDs in request bodies are ignored or rejected.

## 2. Proposed error envelope

Proposed to keep one client error path (similar in spirit to DAYMARK's observed envelope, but independently defined for JARVIS):

```json
{
  "error": {
    "code": "not_found",
    "message": "Conversation does not exist.",
    "details": {}
  }
}
```

- `code`: stable machine-readable string (`validation_error`, `unauthorized`, `forbidden`, `not_found`, `conflict`, `rate_limited`, `provider_unavailable`, `provider_timeout`, `approval_required`, `approval_invalid`, `internal_error`).
- `message`: safe human-readable description; no stack traces, secrets, or internal paths.
- `details`: structured field-level context where safe (e.g., failing field). Never includes another user's data.
- Map validation errors (FastAPI 422) into this shape.
- Status codes: `200` success, `201` created, `204` no content, `400` malformed request, `401` unauthenticated, `403` unauthorized/denied, `404` not found (including cross-scope records where appropriate), `409` conflict, `413` payload too large, `422` semantic validation error, `429` rate limited, `503` provider/external dependency unavailable, `5xx` unexpected server error.

## 3. Collections, pagination, filtering

Proposed conventions (confirm in Phase 1 when the first list endpoint lands):

- Collection response shape: `{ "items": [], "total": 0, "page": 1, "page_size": 25 }`.
- `page` is 1-based; `page_size` default 25, max 100 (values outside range return 422).
- Filter/search parameters are allowlisted; sort fields are allowlisted with deterministic secondary tie-breaker.
- Search text is matched literally with parameterized SQL; wildcard characters are escaped.
- Collection queries are always owner-scoped before counting/pagination.

## 4. Streaming (SSE)

- Streaming chat uses Server-Sent Events (`text/event-stream`) per [ARCHITECTURE.md](ARCHITECTURE.md) §2.
- Proposed event types (to be finalized in Phase 1): message delta, tool/status event (later), usage/metadata where available, completion, error, heartbeat/keepalive.
- Final assistant message persistence happens server-side and completion is reported only after it is stored; stream errors are explicit, not silent truncation.
- Cancellation must propagate to the provider and be reflected in persisted state.
- SSE responses set appropriate cache/proxy headers; no secrets or provider credentials in stream payloads.
- Event names and payload schema are versioned with the API and documented in OpenAPI/API docs when implemented.

## 5. Writes, approvals, and idempotency

- Consequential writes/external side effects require an approval record bound to the exact tool/action and arguments. The API rejects stale, modified, cross-user, or already-used approvals.
- Approval endpoints proposed in [ARCHITECTURE.md](ARCHITECTURE.md) §6 (`/approvals/{id}/approve`, `/approvals/{id}/reject`) are illustrative; confirm naming/shape in Phase 2.
- Authorization is re-checked at execution time.
- Write responses report verified results; failures are surfaced accurately (never a fabricated success). Include before/after details in audit records where applicable.
- Idempotency keys are supported where retries are possible (e.g., integration writes, job delivery) when the underlying API supports it.
- Destructive operations require explicit confirmation and are owner-scoped.

## 6. Provider and integration endpoints

- Provider configuration endpoints accept credentials server-side and return only non-secret metadata/status.
- Provider/model selection is explicit; an API request cannot silently change provider/cost/privacy characteristics. Responses identify the provider and model actually used.
- Provider health endpoint(s) distinguish configuration errors, unreachable service, missing model, and authentication failure without leaking secrets.
- Integration endpoints (later, e.g., DAYMARK) never proxy raw credentials to the browser and never accept a target user ID from the client. Unsupported capabilities return a clear error rather than mock data.

## 7. Security-related HTTP settings

- **Local deployment:** bind to `127.0.0.1` by default (proposed port 8001, ADR-012). Do not expose unauthenticated services on `0.0.0.0` by default.
- **CORS:** allowlist explicit frontend origins from configuration (proposed `JARVIS_CORS_ORIGINS`); no wildcard with credentials.
- **Rate limits:** per user/workspace, especially for auth-sensitive routes, provider calls, research, and tool execution.
- **Request limits:** cap body size, tool output size, and streaming duration; enforce timeouts on outbound calls.
- **Logging:** redact credentials, tokens, cookies, Authorization headers, and sensitive fields; avoid logging full private message content by default.
- **Headers/TLS:** hosted deployments require TLS and standard security headers; local defaults documented at Phase 1.
- **Outbound requests:** validate destinations, block unexpected schemes/internal metadata endpoints, and use allowlists where appropriate (research, integrations).

## 8. Versioning and compatibility

- Additive, backwards-compatible changes within `/api/v1`; breaking changes require `/api/v2` or an explicit migration plan.
- Deprecations documented in changelog and API docs before removal.
- Database migrations are independent of API versioning; review data changes with release notes.

## 9. DAYMARK API observations (external, not JARVIS endpoints)

Read-only inspection of DAYMARK ([DAYMARK_DISCOVERY_REPORT.md](DAYMARK_DISCOVERY_REPORT.md)) found an existing `/api/v1` API with collection/error/timestamp conventions similar in spirit to the above but **no authentication**. JARVIS must not treat those endpoints as an approved integration contract; the required contract and auth flow are defined in [DAYMARK_INTEGRATION.md](DAYMARK_INTEGRATION.md).

## 10. Current implementation status

No JARVIS routes, schemas, SSE events, or auth mechanisms exist yet. The illustrative paths in [ARCHITECTURE.md](ARCHITECTURE.md) §6 are not implemented; do not reference them as live APIs.
