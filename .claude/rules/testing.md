# Testing and Verification Rules

Strategy: [docs/TESTING_STRATEGY.md](../../docs/TESTING_STRATEGY.md). Security suite: [docs/SECURITY_AND_PRIVACY.md](../../docs/SECURITY_AND_PRIVACY.md) §9.

- Every behaviour change includes tests at the appropriate level (unit, integration, security, frontend, contract). A change without relevant tests is incomplete unless explicitly justified.
- Never claim a test, check, build, or install succeeded unless you actually ran it and observed the result. Report exact commands and pass/fail output; state what was not run and why.
- Use fakes for providers, tools, search, and DAYMARK in default tests. No paid cloud API calls, no real DAYMARK server, no network dependency in unit/integration tests.
- Include security tests for user-owned resources: cross-user access denied, approval binding/replay, unauthorized tool execution, prompt-injection policy, secret redaction, no cloud calls in local mode (see threat IDs T-01..T-22).
- Test deterministic time/time zones with fixtures; avoid flaky timing assumptions. Use temporary SQLite databases per test; never touch the developer's local data files.
- Never put real secrets or credentials in fixtures; use clearly synthetic values.
- Phase 0 workspace checks (must pass after docs/workspace changes):
  - `python scripts/check_docs.py`
  - `python scripts/validate_workspace.py`
  - `python scripts/test_hooks.py`
- Once backend/frontend exist, run the documented lint/typecheck/test/build commands for affected areas plus the workspace checks. Do not add expensive tests to post-edit hooks.
- Coverage targets: prioritize security-critical paths and critical user flows; no numeric percentage target is set yet.
