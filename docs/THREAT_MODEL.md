# JARVIS — Threat Model

**Status:** Phase 0 planning analysis. Companion to [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md) (normative security requirements). No application exists to test; mitigation column names required controls and verification expected in implementation.

## 1. Scope

In scope: JARVIS backend, web frontend, future desktop shell, local model runtime (Ollama), optional cloud model providers, future tool execution and approvals, memory, research/web retrieval, reminders/scheduler, integration adapters (DAYMARK and later), local/self-hosted deployments.

Out of scope for this model: compromise of the user's operating system or browser by unrelated malware; physical access attacks; DAYMARK's internal security (owned by DAYMARK, though integration depends on it); hosted SaaS operational controls beyond deployment requirements.

## 2. Assets

| Asset | Why it matters |
|---|---|
| Conversations and messages | Private user content; may contain sensitive personal/work information |
| Memory items and research notes | Durable private context and sources |
| Provider credentials / API keys | Financial and privacy impact if leaked |
| DAYMARK credentials and data | External private productivity records; tenant isolation required |
| Tool execution capability and approvals | Ability to cause external side effects or data loss |
| Audit logs, tool traces, approval records | Accountability and incident investigation |
| Local database and backups | Aggregate of all local user data |
| Host environment (files, shell, process) | High impact if tools gain unrestricted access |
| Availability of local service and reminders | Missed reminders; denial of service |

## 3. Actors and trust boundaries

**Actors:** local single user; authenticated multi-user account holder; unauthenticated network client (if mistakenly exposed); malicious or compromised web page / retrieved document (indirect prompt injection); malicious or compromised model output (hallucination or manipulated); compromised/curious cloud provider; malicious integration response or tool output; external attacker (SSRF target, credential thief); malicious dependency/supply-chain actor; DAYMARK user attempting to reach another user's data through JARVIS.

**Trust boundaries:**

1. Browser/desktop UI ↔ JARVIS API (HTTPS; auth; untrusted request input)
2. JARVIS API ↔ local database (owner-scoped queries; secrets references)
3. JARVIS ↔ Ollama on localhost (trusted endpoint by default; remote Ollama endpoint requires explicit trust configuration)
4. JARVIS ↔ optional cloud provider (explicit user selection; data leaves local boundary; provider billed)
5. JARVIS ↔ DAYMARK API (authenticated user-scoped credential; DAYMARK enforces authorization)
6. JARVIS ↔ retrieved web content / search results (untrusted data)
7. Agent runtime/tool execution ↔ host/network (least privilege; approval; timeouts)
8. Scheduler worker ↔ database/notification channels (persistent jobs; idempotency)

## 4. Threat register

Severity is an initial planning estimate (High/Medium/Low); reassess in each phase design review. Mitigations reference baseline requirements in [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md) § sections.

| ID | Threat (category) | Scenario | Impact | Likelihood | Mitigations (target) | Verification | Residual risk |
|---|---|---|---|---|---|---|---|
| T-01 | Cross-tenant data access (IDOR) | User A requests conversation/memory/reminder/trace ID belonging to User B | High | Medium | Server-side identity; scope every query/mutation; authz in service boundary; DB constraints/indexes; 404-style non-disclosure (`SECURITY_AND_PRIVACY.md` §2) | Cross-user access tests for every owned resource (§9) | Mis-scoped new endpoints; require review checklist |
| T-02 | Trusting client-supplied owner ID | Request body/query contains `user_id`/`workspace_id` and API trusts it | High | Medium | Never accept owner IDs from client; resolve from session; schema rejects/ignores (`§2`) | API tests with forged owner fields | Low if consistently enforced |
| T-03 | Secret leakage | API keys/tokens printed in logs, traces, errors, frontend bundle, or activity UI | High | Medium | Env/secret store; secret references only; redaction; no `VITE_` secrets; `.env` ignored; never return secrets (`§3`) | Secret-redaction tests; log/response scan; grep/bundle checks | Debug logging mistakes |
| T-04 | Committed secrets | Developer/agent writes `.env` or keys to repo | High | Medium | `.gitignore`; `.env.example` placeholders; file-write hook guard; review; secret scanning in CI (proposed) | `.gitignore` check; hook tests; manual diff review | Hook is heuristic; human must still review |
| T-05 | Indirect prompt injection | Web page/document/tool output contains instructions that try to change policy, call tools, or exfiltrate data | High | High | Treat retrieved/model/tool content as untrusted data; instruction hierarchy; policy evaluated outside model; strict tool schemas; allowlists (`§5`) | Injection fixture tests (Phase 2/6) | Model may still be persuasive within allowed tools; keep read-only default + approvals |
| T-06 | Unauthorized tool execution | Model calls a tool the user/mode disallows, or unknown tool | High | Medium | Tool registry with permissions/risk/mode checks; deny by default; no unrestricted shell/FS/code tools; re-check at execution (`§4`, §6) | Unauthorized tool execution tests | Policy gaps in new tools; review each tool |
| T-07 | Approval bypass / replay | Write executes without approval; stale approval reused for changed args or another user; approval replay | High | Medium | Exact action+arg binding; single-use/expiry; re-check auth at execution; server-side enforcement; audit (`§4`) | Approval replay/changed-args/cross-user tests | Race conditions; test concurrency |
| T-08 | Fabricated action success | Assistant claims a write succeeded though API failed/timed out | Medium | High | Verify tool result before reporting; structured failures; no invented API responses; integration errors surfaced accurately (`§6`, DAYMARK contract) | Failure-path tests for every write tool | Partial integration failures require careful handling (Phase 5) |
| T-09 | Silent cloud provider switch / surprise cost | Local model fails and app falls back to paid cloud, or cloud used without explicit consent | Medium–High | Medium | Explicit provider config/selection; no silent substitution; visible provider/model and usage/cost; local-only mode makes no cloud calls (`§7`, PRD PROV-04) | Config/provider selection tests; stub cloud client asserting zero calls in local mode | Misconfigured provider chain; keep selection explicit |
| T-10 | Provider credential theft via SSRF/URL tricks | User/model-controlled URL causes JARVIS to call internal/metadata endpoints or leak headers | High | Medium | Validate/allowlist outbound destinations for research/integrations; block metadata/link-local/internal ranges; no arbitrary URL fetching with credentials | SSRF test suite in research/integration phases | Complex URL parsers; use vetted HTTP stack |
| T-11 | Runaway agent / resource exhaustion | Tool loop, huge output, long generation, or flood of requests exhausts 8 GB host or provider quota | Medium | Medium | Max tool calls/time/token budget; per-tool timeout/output cap; loop detection; cancellation; per-user rate limits (`§6`) | Limit/cancellation tests; load sanity check | Local model slowness; document expected limits |
| T-12 | Local service exposure | Backend bound to `0.0.0.0` without auth exposes private chats/tools on LAN | High | Medium | Bind `127.0.0.1` by default; explicit opt-in for remote; auth required for multi-user; CORS allowlist (`§2`, §7) | Startup/config default tests; docs check | Users intentionally exposing service must configure auth/TLS |
| T-13 | Secrets at rest on hosted deployment | Database compromise exposes provider/integration tokens | High | Low–Medium | Encrypt user secrets at rest; secret manager; least-privilege DB; backups protected (`§3`, §8) | Deployment checklist; ADR for encryption strategy (open) | Open decision; required before hosted/multi-user production |
| T-14 | DAYMARK cross-user access via JARVIS | JARVIS uses a global DAYMARK credential or trusts IDs, exposing other users' tasks | High | High (if built prematurely) | API-only; user-scoped credential per request; DAYMARK-side authorization; no global credential; integration disabled until DAYMARK auth exists (`DAYMARK_INTEGRATION.md` §3, §7) | Cross-user DAYMARK connector tests; prerequisite gate | **Blocked:** DAYMARK currently lacks auth/ownership |
| T-15 | Direct DAYMARK database access | Shortcut implementation connects to DAYMARK Postgres | High | Low | ADR-007 prohibition; dedicated adapter boundary; review; no DAYMARK DB settings in `.env.example` | Code review/grep; architecture check | Human discipline |
| T-16 | Reminder/job abuse or duplicates | Spoofed job creation, duplicate delivery, missed DST handling, spoofed notifications | Medium | Medium | Owner-scoped jobs; idempotency keys; retries with status; time-zone/DST tests; quiet hours; rate limits (`§6`) | Scheduler restart/idempotency/timezone tests | Host offline limitation documented |
| T-17 | Malicious dependency / skill / supply chain | Compromised npm/PyPI package, script, or external skill executes code or exfiltrates data | High | Medium | Minimal dependencies; verify sources/license; lockfiles; review external skills before install (none installed); no unreviewed hooks; CI dependency review; pinned actions | Dependency review; provenance records; audit logs in CI (proposal) | Ecosystem risk remains; avoid broad permissions |
| T-18 | Unsafe default tooling / high-risk dev tools | Shell, filesystem, terminal, or browser tools exposed to model | High | Medium | Excluded from default config; separately permissioned; sandbox where possible; approval-gated; never in MVP (`PRODUCT_SPEC.md` §4.10, PRD WRITE-03) | Architecture review; tool policy tests | Future high-risk tools require dedicated threat review |
| T-19 | Data export/delete leakage | Export includes another user's data or secrets; delete leaves recoverable data or deletes others' data | High | Low–Medium | Owner-scoped export/delete; exclude secrets; confirm and verify persistence; retention policy before production (`§7`, §8) | Export/delete isolation and content tests | Backups/retention policy TBD |
| T-20 | Audit log tampering or gaps | Missing trace for a tool write/approval; logs contain secrets | Medium | Medium | Append-only/audited events; actor/timestamp/result; redaction; retention; review logging on all write paths (`§4`, §8) | Tests asserting audit events for each write/approval | Log storage hardening in production TBD |
| T-21 | Malicious uploaded/retrieved file | Oversized or crafted file causes parser exploit/DoS; injected instructions | Medium–High | Medium | Size/type limits; treat content as untrusted; sandbox/avoid native parsers in MVP; policy unchanged by content | Upload tests when feature exists | Parser vulnerabilities in dependencies |
| T-22 | Update / migration data loss | Migration drops data or breaks on PostgreSQL vs SQLite | Medium | Low–Medium | Review migrations; backup guidance; upgrade path tests before release; reversible where practical (`§8`) | Migration upgrade tests in CI/release checklist | Manual backup responsibility documented |

## 5. Security invariants (must remain true)

1. No cloud provider is contacted for inference unless the user explicitly configured/selected it, and the active provider/model is visible.
2. Tool writes/external side effects cannot execute without a valid, exact-argument, non-reused approval; authorization is re-checked at execution time.
3. No user can read, modify, delete, export, or infer another user's records in any multi-user deployment.
4. Model output, retrieved content, uploaded files, and integration responses never change policy or grant permissions.
5. Secrets never appear in source control, logs, traces, error messages, API responses, or frontend bundles.
6. JARVIS never connects directly to DAYMARK's database and never modifies DAYMARK; integration is blocked until user-scoped authenticated APIs exist.
7. The default local configuration exposes no unrestricted shell, filesystem, browser, or arbitrary code execution capability.

## 6. Assumptions and open security decisions

- Hosted/multi-user secret-at-rest encryption strategy is undecided → **must be resolved before any multi-user hosted deployment**.
- Data retention durations (audit logs, usage, deleted content) are undecided → define before production.
- Authentication mechanism for self-hosted multi-user deployment is not selected (beyond "required") → decide in the phase introducing multi-user auth; local single-user must share the same authorization boundary.
- Remote Ollama endpoint trust model: treated as explicitly trusted endpoint when configured; must be documented before supporting remote Ollama.
- DAYMARK authentication/authorization is an external prerequisite currently absent; integration work must not proceed by weakening JARVIS rules.
- Hooks in `.claude/` are development guardrails, not part of the product's security boundary and not a sandbox. They are heuristic and can be bypassed by unhandled shell/interpreter constructs (including encoded PowerShell and arbitrary scripts), broad directory Grep globs, or tools outside the configured matchers; malformed security-hook input is denied conservatively, and protected-file checks include directory-destination copy/move targets and recognized PowerShell colon-bound path parameters. OS-level permissions and human review remain necessary. See [AGENT_WORKSPACE.md](AGENT_WORKSPACE.md).

## 7. Review cadence

Update this threat model whenever a phase adds a new trust boundary, tool category, integration, provider, or deployment mode. Security-reviewer subagent findings and security tests should reference threat IDs (T-xx) for traceability.
