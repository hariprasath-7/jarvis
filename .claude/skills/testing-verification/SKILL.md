---
name: testing-verification
description: Plan, add, and run JARVIS tests and quality-gate verification, including unit, integration, security, frontend, and tooling checks, and report exact observed results. Use when implementing behaviour changes, adding tests, fixing failures, or preparing a verification report.
---

# Testing and Verification

## When to use

- Before/while implementing any behaviour change (tests accompany code).
- When adding or reviewing test suites, security tests, or CI checks.
- When running quality gates and reporting results for a task or review.

## Required documents to read

1. [docs/TESTING_STRATEGY.md](../../../docs/TESTING_STRATEGY.md) — test levels, security suite, fixtures, CI proposal, reporting format.
2. [docs/DEVELOPMENT_WORKFLOW.md](../../../docs/DEVELOPMENT_WORKFLOW.md) §4 — quality gates; §1 — never claim unrun tests passed.
3. [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) §9 — minimum security test suite.
4. [docs/FEATURE_SPECIFICATIONS.md](../../../docs/FEATURE_SPECIFICATIONS.md) and [docs/PRD.md](../../../docs/PRD.md) — acceptance criteria to trace tests against.
5. [docs/THREAT_MODEL.md](../../../docs/THREAT_MODEL.md) — threat IDs for security tests.
6. `.claude/rules/testing.md` and actual repository tool configuration (`pyproject.toml`, `package.json`, scripts) when present.

## Workflow

1. Identify behaviour/acceptance criteria and affected boundaries; inspect existing tests and configured commands before writing. If application tooling does not exist yet (Phase 0), verify only available checks and say so.
2. Choose appropriate levels: unit for logic/schemas/policies; integration for API + temp SQLite + SSE with fakes; security for cross-user/approval/injection/redaction/cloud-switch; frontend Vitest/RTL for states and accessibility; contract tests for adapters; tooling tests for scripts/hooks.
3. Design deterministic fixtures: fake provider/search/tools, fake DAYMARK transport, temporary DB, fixed clocks/time zones, synthetic token-like strings (never real secrets). Keep default tests offline and free.
4. Write tests that fail for the right reason first where practical; assert outcomes not implementation trivia; include error/cancel/partial-failure paths and negative security cases.
5. Run the exact configured commands for affected areas plus workspace checks:
   - `python scripts/check_docs.py`
   - `python scripts/validate_workspace.py`
   - `python scripts/test_hooks.py`
   - backend/frontend lint, typecheck, tests, build once configured (use actual `pyproject.toml`/`package.json` scripts).
6. Observe output; fix failures and re-run. Record exact commands, pass/fail counts, and any skipped/unrun items with reasons.
7. Map security tests to threat IDs and note any missing suite items as gaps; do not hide failures.
8. If a test exposes a product/architecture issue, record it and flag for decision rather than weakening assertions silently.

## Constraints and safety rules

- Never state that a test/check passed without actually running it and seeing the result. If a command cannot run (missing tooling/dependency), report that plainly.
- Do not use real cloud credentials, live DAYMARK data, or the user's local database in tests.
- Do not add expensive tests to post-edit hooks; CI/manual commands are the place for suites.
- Do not install test dependencies without need/approval; if a package is required, explain why first.
- Do not weaken security tests or mark critical ones skip without justification.
- Do not commit/push or modify DAYMARK.

## Verification checklist

- [ ] Acceptance criteria mapped to tests; missing items identified.
- [ ] New/changed tests are deterministic and offline by default; fakes/temp DB used.
- [ ] Required security cases considered (cross-user, approvals, injection, secrets, no cloud in local mode).
- [ ] All relevant commands actually run; exact commands and observed results recorded.
- [ ] Failures fixed or reported honestly; skipped/unrun items listed with reasons.
- [ ] Workspace checks pass after docs/workspace edits.

## Expected deliverables

- Tests added/updated and verification report with exact commands, pass/fail results, failures (if any), and unrun/skipped items.
- Gap list for missing coverage/security suites, if any.
