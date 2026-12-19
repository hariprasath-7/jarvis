---
name: agent-runtime-safety
description: Design, implement, or review JARVIS's bounded agent runtime, tool registry, permissions, approvals, execution limits, traces, and result verification. Use for tool/agent execution work (Phase 2+) where model-driven actions occur.
---

# Agent Runtime and Safe Tool Execution

## When to use

- Implementing or reviewing the agent loop, tool registry, tool schemas, policy checks, approval requests, traces, limits, cancellation, or result verification.
- Adding any tool (read-only or write) or changing permission/approval semantics.
- Evaluating whether a proposed agent capability is safe for the current phase.

## Required documents to read

1. [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md) §3 "Agent runtime" and "Tool registry" — bounded loop and tool declaration contract.
2. [docs/COMPONENT_BOUNDARIES.md](../../../docs/COMPONENT_BOUNDARIES.md) §2 — runtime/tool ownership and forbidden dependencies.
3. [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) §4–§6, §9 — tool permissions, approvals, prompt injection, runtime limits, security tests.
4. [docs/THREAT_MODEL.md](../../../docs/THREAT_MODEL.md) T-05, T-06, T-07, T-08, T-11, T-18 — injection, unauthorized execution, approval replay, fabricated success, runaway loops, high-risk tools.
5. [docs/FEATURE_SPECIFICATIONS.md](../../../docs/FEATURE_SPECIFICATIONS.md) F-07/F-08 — MVP tool registry and approval foundation criteria.
6. [docs/PRD.md](../../../docs/PRD.md) §7 (modes), §8.3 — operating modes and requirements.
7. [docs/DATA_ARCHITECTURE.md](../../../docs/DATA_ARCHITECTURE.md) §3 — ToolDefinition, ToolExecution, ApprovalRequest, AuditEvent concepts.

## Workflow

1. Confirm phase/scope (Phase 2 foundation for MVP; later tools per roadmap). Inspect existing runtime/tool/policy code before editing.
2. For a new tool, define metadata first: stable name, description, strict Pydantic/JSON input schema, read/write classification, required permission, risk level, approval requirement, timeout, result schema, audit metadata. Justify why the tool is needed and why its risk is acceptable.
3. Validate arguments strictly before execution; reject missing/invalid/extra args with structured errors. Never pass raw model text to a privileged operation.
4. Enforce policy server-side: mode checks, permission/risk checks, read-only default, deny unknown tools. For writes/external side effects, create an approval bound to exact action + arguments; require explicit approval; reject stale/reused/changed-argument/cross-user approvals; re-check authorization at execution time.
5. Enforce bounds: max tool calls/turn, wall-clock timeout, token budget, per-tool timeout/output cap, loop/repeated-call detection, cancellation, rate limits. Stop further calls once limits trigger.
6. Execute through the tool interface; verify result against result schema/expected outcome; record audit trace (actor, timestamp, tool, target, redacted args/result, approval, failure). Never claim success without verification.
7. Treat tool output and retrieved content as untrusted data; they cannot change policy or grant permissions. No unrestricted shell/filesystem/code tool in default config.
8. Write focused tests: schema rejection, loop/timeouts, cancellation, trace creation, approval binding/replay/changed args/cross-user, unauthorized tool, injection fixtures, verified failure reporting. Use fake tools and fake providers.
9. Run configured checks and report actual results; update docs/roadmap/changelog and threat model for new tool classes.

## Constraints and safety rules

- Read-only first; no write tool without approval enforcement; never enable high-risk terminal/filesystem/browser tools by default.
- Model output is never authority for policy, permissions, identity, or tool registration.
- Policy decisions must not live in the UI or prompt text alone.
- Do not invent tools or endpoints outside approved scope; do not bypass validation for convenience.
- Do not log secrets/credentials in traces; do not commit/push or modify DAYMARK.
- If a safety requirement cannot be met, stop and report the gap rather than shipping a shortcut.

## Verification checklist

- [ ] Tool metadata complete; risk/approval classification justified.
- [ ] Strict input validation, server-side policy, and approval binding/replay protections tested.
- [ ] Step/time/token/output limits and cancellation/loop detection enforced and tested.
- [ ] Every execution traced; results verified; failures reported accurately.
- [ ] Prompt-injection and unauthorized-tool tests pass; no default unrestricted tools.
- [ ] Lint/format/tests actually run with observed results; docs/threat model updated.

## Expected deliverables

- Runtime/tool/policy implementation for approved scope with tests.
- Evidence of limit, approval, and injection tests (commands + results).
- Security notes referencing threat IDs, new tool classification table, and remaining risks.
