---
name: architecture-and-adr
description: Evaluate and document JARVIS architecture changes, component boundaries, data ownership, interfaces, and Architecture Decision Records. Use when a task introduces a new module, dependency, boundary change, storage/provider/integration design, or significant technical trade-off.
---

# Software Architecture and ADR Management

## When to use

- Adding or changing module boundaries, dependencies, provider/search/integration interfaces, data ownership, storage, auth, or deployment design.
- Choosing a technology or library, or resolving an item in `docs/DECISIONS.md` or `docs/BASELINE_REVIEW.md`.
- Reviewing a proposal against baseline architecture and roadmap sequencing.

## Required documents to read

1. [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md) — baseline architecture (normative).
2. [docs/COMPONENT_BOUNDARIES.md](../../../docs/COMPONENT_BOUNDARIES.md) — ownership and dependency rules.
3. [docs/DATA_ARCHITECTURE.md](../../../docs/DATA_ARCHITECTURE.md) — conceptual entities and tenancy.
4. [docs/API_CONVENTIONS.md](../../../docs/API_CONVENTIONS.md) — proposed interfaces and error conventions.
5. [docs/PRD.md](../../../docs/PRD.md) and [docs/IMPLEMENTATION_ROADMAP.md](../../../docs/IMPLEMENTATION_ROADMAP.md) — requirements and phase fit.
6. [docs/DECISIONS.md](../../../docs/DECISIONS.md) — existing ADRs (001–008 normative baseline) and new proposals.
7. [docs/TECH_STACK.md](../../../docs/TECH_STACK.md) when evaluating technology; [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) and [docs/THREAT_MODEL.md](../../../docs/THREAT_MODEL.md) for security impact.

## Workflow

1. Restate the problem and constraints; identify which baseline decision/requirement applies and whether the change touches a pending decision (license, provider choice, port, etc.).
2. Inspect current repository/files — do not assume components exist.
3. Evaluate at least two options (including "do nothing" or deferring) with trade-offs: complexity, operational cost, compatibility with the 8 GB RAM / 4 GB VRAM dev machine, self-hosting, security, maintenance, reversibility.
4. Check compatibility with the modular monolith architecture and dependency direction (API → services → adapters); ensure no duplicated responsibilities across components.
5. Prefer the smallest reversible change consistent with the roadmap phase. Reject technology chosen only because it is trending.
6. If the change is significant, draft an ADR to append to [docs/DECISIONS.md](../../../docs/DECISIONS.md): number, title, status (Proposed/Accepted/Rejected/Superseded), context, decision, alternatives, reasons/trade-offs, consequences, confidence. Do not modify ADR-001..008 text; supersede if needed via a new ADR.
7. Update `COMPONENT_BOUNDARIES.md`, `DATA_ARCHITECTURE.md`, `API_CONVENTIONS.md`, or `TECH_STACK.md` as applicable, and record any baseline-doc change in `docs/BASELINE_REVIEW.md`.
8. If implementation is in scope, confirm the change stays within the approved phase. For independent review, ask the read-only `software-architect` subagent (`@agent-software-architect`) to challenge boundaries; relay concrete findings.
9. Run `python scripts/check_docs.py` after doc edits.

## Constraints and safety rules

- Baseline `docs/ARCHITECTURE.md` and ADR-001..008 remain normative unless a new approved ADR/supersession exists.
- Do not invent implemented components, endpoints, or data fields; mark conceptual/illustrative content as such.
- Do not decide open product/legal/security decisions (license, cloud provider, secret encryption strategy) on the user's behalf; record them as pending.
- Do not propose microservices, heavy infrastructure, or heavyweight orchestration frameworks without concrete operational evidence.
- DAYMARK stays API-only (ADR-007); no direct database access design.
- Do not start implementation in a planning-only task.

## Verification checklist

- [ ] Problem, constraints, and baseline mapping stated.
- [ ] Alternatives and trade-offs documented; recommendation and confidence given.
- [ ] ADR added/updated if significant (status accurate; existing ADRs preserved).
- [ ] Component/data/API/tech docs updated where affected; baseline changes recorded.
- [ ] Security/privacy impact noted with threat references where relevant.
- [ ] Phase scope respected; no invented implementation claims.
- [ ] `python scripts/check_docs.py` passes.

## Expected deliverables

- Architecture decision record (or explicit "no ADR needed" rationale).
- Updated companion docs as needed.
- Summary of alternatives, recommendation, confidence, and any pending human decisions.
