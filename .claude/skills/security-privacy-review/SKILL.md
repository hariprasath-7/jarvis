---
name: security-privacy-review
description: Review JARVIS changes or designs for security and privacy risks against the project's security requirements and threat model, including tenancy, secrets, tools, approvals, prompt injection, SSRF, cloud disclosure, and logging. Use before accepting changes touching sensitive boundaries or during design reviews.
---

# Security and Privacy Review

## When to use

- Any change touching identity/auth, owner scoping, data models, secrets/config, provider/cloud data flow, tool execution, approvals, integrations (including DAYMARK), research/web retrieval, logging, exports/deletes, or deployment.
- Reviewing a feature spec or architecture proposal before implementation.
- Preparing a pre-release security review.

## Required documents to read

1. [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) — normative requirements (§1–§9).
2. [docs/THREAT_MODEL.md](../../../docs/THREAT_MODEL.md) — threat register T-01..T-22, invariants, open decisions.
3. [docs/DAYMARK_INTEGRATION.md](../../../docs/DAYMARK_INTEGRATION.md) and [docs/DAYMARK_DISCOVERY_REPORT.md](../../../docs/DAYMARK_DISCOVERY_REPORT.md) — API-only rule and current auth blocker.
4. [docs/API_CONVENTIONS.md](../../../docs/API_CONVENTIONS.md) §7 and [docs/DATA_ARCHITECTURE.md](../../../docs/DATA_ARCHITECTURE.md) §2, §4, §6–§7.
5. The actual changed files/diff and relevant feature spec/PRD.
6. `.claude/rules/security.md`.

## Workflow

1. Define review scope: files/sections/design, data flows, actors, and trust boundaries crossed.
2. Map the change to requirements and threats (T-xx). Look for: missing server-side identity/ownership scoping; trusting client IDs; secrets in source/logs/errors/bundles/responses; prompt-injection path where untrusted content can influence tool/policy; tool args not strictly validated; writes without exact-arg approval or with replay/stale approval; authorization not re-checked at execution; silent cloud/provider switching; SSRF/outbound destination issues; localhost binding/CORS weaknesses; missing rate limits/limits/timeouts; audit gaps or unredacted logs; unsafe defaults (shell/filesystem/browser/arbitrary code); direct DAYMARK DB or global credential; export/delete leakage; retention undefined.
3. Check for over-trust in the UI or model output; verify enforcement is server-side.
4. Check tests: are the §9 security tests present/updated (cross-user access, unauthorized tool, approval replay, injection, secret redaction, local-mode no cloud calls)? Identify missing cases.
5. Optionally ask the read-only `security-reviewer` subagent (`@agent-security-reviewer`) for an independent pass; relay concrete findings with evidence.
6. Classify findings by severity with exact file/section references, threat ID, failure scenario, and required fix. Distinguish blocking issues from recommendations/residual risks. Do not claim tests were run unless you ran them.
7. Produce a resolution plan/checklist; note any decision needing human approval (encryption strategy, retention, auth design, cloud provider).

## Constraints and safety rules

- Do not disclose real secrets or copy sensitive values into reports; use redacted references.
- Do not modify `D:\daymark` or attempt to test against real user data; do not perform offensive scanning.
- Do not approve/waive security requirements yourself; blocking issues remain blocking until fixed or explicitly accepted by the human.
- Do not invent test results or runtime evidence; mark unverified aspects clearly.
- Do not weaken permissions/hooks or grant broad permissions to make review simpler.

## Verification checklist

- [ ] Scope and trust boundaries identified.
- [ ] Each relevant requirement/threat checked against actual code/design with evidence.
- [ ] Findings have severity, threat ID, scenario, location, and concrete fix.
- [ ] Missing security tests listed with expected behavior.
- [ ] Open decisions/blockers flagged; residual risk stated.
- [ ] Report contains no secrets or unverified success claims.

## Expected deliverables

- Security review report: scope, findings (ordered by severity), required tests, open decisions, residual risk, blocking yes/no.
- If fixes are in scope, implemented fixes plus re-review notes and actual verification results.
