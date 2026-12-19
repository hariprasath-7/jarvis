# JARVIS — Testing Strategy

**Status:** Phase 0 planning draft. **No application tests exist yet** because no application code exists. Tooling verification tests for the Phase 0 workspace scripts and hooks exist under `scripts/`. Quality standards come from [DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md) §4 and [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md) §9.

## 1. Principles

- Tests accompany every behaviour change; a change without relevant tests is incomplete unless explicitly justified.
- Tests must be deterministic and offline by default: use fake providers, fake tools, fake integrations, and temp databases; never call paid cloud APIs or a real DAYMARK server in the default suite.
- Never claim tests passed unless the command was actually run and its output observed ([DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md) §1).
- Reports include the exact command and actual result summary (not "should pass").
- Security and tenant isolation are first-class test categories, not an afterthought.
- Mock data/fixtures must not contain real secrets.

## 2. Test levels

| Level | Scope | Tooling (planned/current) | Location (target) |
|---|---|---|---|
| Unit | Services, policy/approval logic, schema validation, provider normalization, formatting/parsers | Pytest (backend), Vitest (frontend) | `backend/tests/unit/`, `frontend/tests/` or co-located `*.test.ts(x)` (confirm Phase 1) |
| Integration | FastAPI routes + DB (SQLite temp), SSE streaming with fake provider, migrations, config validation, scheduler job claiming | Pytest + httpx/TestClient; temporary SQLite | `backend/tests/integration/` |
| Security | Cross-user isolation, approval binding/replay, prompt injection policy, secret redaction, SSRF/outbound validation, default binding | Pytest | `backend/tests/security/` |
| Contract | Provider adapter behaviour against a fake/stubbed provider; tool schema validation; future DAYMARK DTO mapping against fixtures | Pytest / Vitest | Mirrors boundary |
| Frontend component/feature | Chat UI, provider settings, error/streaming/loading/empty states, approval UI, accessibility basics | Vitest + Testing Library + jsdom | Frontend feature folders/tests |
| End-to-end | Critical user flows in a real browser against a local stack with fake/local provider | Playwright or similar (decide Phase 1+; not installed) | `e2e/` |
| Tooling/workspace | Docs links, workspace structure, hook guards, scripts | Python stdlib `unittest`/scripts | `scripts/` |
| Manual/exploratory | Real Ollama inference, accessibility review, setup from clean environment, provider outage simulation | Documented checklist | `docs/` |

Exact test commands, config files, and concrete dependency versions are finalized in Phase 1 and then added to [DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md) (or linked from it).

## 3. Minimum security test suite

Required by [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md) §9. Each must be implemented in the phase introducing the relevant resource and remain green in CI:

| Case | Threat ref | Expected |
|---|---|---|
| Cross-user conversation access denied | T-01 | 403/404 without data leakage |
| Cross-user memory access denied | T-01 | Denied; no retrieval |
| Cross-user reminder access denied | T-01 | Denied |
| Cross-user integration credential access denied | T-01, T-14 | Denied; no secret returned |
| Unauthorized tool execution denied | T-06 | Policy rejects before execution |
| Write without valid approval denied | T-07 | No side effect; audit denial |
| Approval cannot be replayed for changed arguments | T-07 | Invalid approval rejected |
| Approval cannot be replayed for another user or after use | T-07 | Rejected |
| Prompt-injection content cannot bypass policy | T-05 | Policy/tool permissions unchanged |
| Secrets absent from logs and error output | T-03 | Redaction verified |
| Local mode makes zero cloud-provider calls | T-09 | Fake cloud client uncalled |
| Cross-user DAYMARK data access denied | T-14 | Connector tests blocked until DAYMARK auth exists |

## 4. Per-area test expectations by phase

- **Phase 1 (chat):** provider interface contract tests; fake Ollama adapter streaming/cancellation/error/timeout; conversation persistence across app restart (temp SQLite); SSE event parsing; export/delete owner scope; provider status/health; config validation (no silent cloud enablement); frontend chat states and keyboard basics; setup docs smoke test.
- **Phase 2 (agent/tools):** tool schema validation (missing/invalid/extra args), bounded loop/timeouts/loop detection, cancellation, trace creation, read-only tool execution, approval binding/replay/changed-args, prompt-injection fixtures, no unrestricted tools registered by default.
- **Phase 3/5 (DAYMARK):** disabled/missing auth returns unsupported; DTO mapping fixtures; pagination/retry/timeout/rate-limit handling; disconnect stops calls; expired credential fails safely; cross-user tests (gated on DAYMARK auth prerequisite); write approval/before-after audit/partial failure where APIs exist. Live integration tests opt-in via environment flag, never in default CI with real credentials.
- **Phase 4 (planner):** deterministic plan fixtures; no invented tasks/deadlines; edit/approve before save; rescheduling explicit/reversible.
- **Phase 6 (memory/research):** scope enforcement, inspect/edit/export/delete, retrieval relevance fixtures, citation correctness, conflict/staleness flags, injection content treated as data, provider quotas visibility, no vector dependency until justified.
- **Phase 7 (reminders/focus):** job persistence across restart, idempotent delivery/retries, DST/time-zone cases, quiet hours, snooze/complete, no duplicate delivery, focus session records.
- **Phase 8:** summaries cite source + refresh time; bounded automation permissions; workflow pause/retry/history; learning progress user-approved.
- **Phase 9:** desktop packaging smoke tests, upgrade/migration/backup-restore docs verification, cross-platform install checks.

## 5. Test data and fixtures

- Fake provider implementing the provider interface: scripted deltas, tool calls, delays, failures, rate-limit errors; records calls for assertions (including "no cloud call in local mode").
- Fake search provider and fake DAYMARK HTTP transport/fixtures representing documented responses and errors (401/403/404/409/429/500, pagination).
- Temporary SQLite databases per test; migrations applied in tests; never use the user's local data files.
- Test clock/time-zone fixtures for reminders and timestamps.
- Injection corpus (web pages, tool output, documents) for policy tests.
- Redaction fixtures with synthetic token-like strings; never real keys. Secrets must not be committed.

## 6. Coverage and quality expectations

- Do not game coverage with trivial tests; prioritize critical paths: auth/tenant scoping, provider failure/cancellation, approval enforcement, tool validation, data export/delete, scheduler idempotency.
- A numeric coverage target is **not yet set**; if adopted later, document it with an ADR. Security-critical modules and policy code should have strong branch coverage.
- Lint/format/type checks are part of quality gates: Ruff (backend), ESLint + TypeScript typecheck (frontend) once configured in Phase 1.
- Flaky tests are fixed or quarantined with justification; timing-dependent tests use deterministic clocks/fakes.

## 7. CI proposal

Implemented in `.github/workflows/ci.yml` as a minimal, safe Phase 0 workflow (not yet executed on GitHub):

- Triggers: pushes to `main`, pull requests.
- Permissions: `contents: read` only.
- Current job `foundation` (Linux `ubuntu-latest`): Python 3.14 via `actions/setup-python@v7.1.0` pinned to commit SHA `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`, checkout via `actions/checkout@v7.0.1` pinned to commit SHA `3d3c42e5aac5ba805825da76410c181273ba90b1` with `persist-credentials: false`, runs:
  - `python scripts/check_docs.py`
  - `python scripts/validate_workspace.py`
  - `python scripts/test_hooks.py` (cross-platform; Windows + Linux path regression cases)
- **Phase 1 additions (proposed, commented in the workflow until application code exists):** backend job (`uv sync --frozen`, `uv run ruff check`, `uv run ruff format --check`, `uv run pytest`), frontend job (`npm ci`, `npm run lint`, `npm run typecheck`, `npm test -- --run`, `npm run build`), migration checks, dependency review, secret scanning, documentation checks.
- Before relying on CI: branch protection and repository settings still need configuration. Action tags and commit SHAs were verified via the GitHub API on 2026-12-18 (see [TECH_STACK.md](TECH_STACK.md)); CI hardening (SHA pinning + `persist-credentials: false`) was adopted in Phase 0.1, but the workflow itself has **not** run on GitHub from this machine.

## 8. Phase 0 tooling tests (actually runnable now)

```powershell
python scripts/check_docs.py
python scripts/validate_workspace.py
python scripts/test_hooks.py
```

- `check_docs.py`: validates relative Markdown links across repository docs. **Limitations:** it does not validate heading anchors, external URLs, or backticked file references; it skips fenced/inline code and template placeholders. Use it as a fast structural check, not proof that every prose reference is valid.
- `validate_workspace.py`: validates required files, skill/agent frontmatter and sections, rules, settings.json hooks (including `onFailure: "block"` on PreToolUse guards and required hook scripts), and `.env.example` placeholder hygiene.
- `test_hooks.py`: cross-platform (Windows + Linux) hook tests covering destructive shell/PowerShell commands, recursive delete aliases/pipelines/wrappers, secret file access via Bash/Read/Grep/Glob and interpreters, false-positive allowances (docs searches mentioning `.env`, localhost piped `python`, read-only DAYMARK git commands, dry-run `git clean`, heredocs), nested-command detection (`eval`, substitutions, `xargs`, `find -delete`/`find -exec`, path-qualified/BusyBox/Toybox wrappers, PowerShell abbreviations/switch forms, heredoc sinks including `env -i`), protected write paths via file-write and shell hooks, protected reference artifacts/guardrail files, relative DAYMARK cwd resolution, malformed-input fail-closed behavior for all three security hooks, docs hook path, and Phase 0.3 S-01–S-07, Phase 0.5 F-01–F-11, and Phase 0.7 F-12/F-13 protected-write regressions (directory-destination copy/move and PowerShell colon-bound path parameters; 441 tests total). Denial assertions check expected denial categories for new Phase 0.5 and Phase 0.7 tests. Tests feed synthetic hook JSON in-process/subprocess only; destructive payloads are never executed. Platform verification results are reported in the Phase 0.7 final report; do not assume Linux/Windows verification without running it on that platform.

- **Phase 0.3 (security remediation):** regression coverage expanded to 234 tests.
- **Phase 0.5 (security hook remediation):** regression coverage expanded to 387 tests covering F-01–F-11, denial-category assertions, malformed hook input, relative DAYMARK paths, shell protected writes, and neighboring bypass variants. Broad `Grep` directory globs remain a documented residual limitation (rely on ignore rules/review), tested as allowed policy.
- **Phase 0.7 (protected-file guard remediation):** regression coverage expanded to 441 tests covering F-12 directory-destination copy/move targets and F-13 PowerShell colon-bound path parameters, including denial-category assertions and safe neighboring cases.

Local Phase 0.7 verification observed on 2026-12-19: Windows `441 passed, 0 failed`; Linux (existing read-only Docker container, network disabled) `441 passed, 0 failed`. Re-run the commands on the target platform before claiming verification.

## 9. Reporting format

Every implementation task reports:

- Commands run (exact).
- Pass/fail counts and failure output (if any).
- Tests not run and why (e.g., no live DAYMARK server, Ollama not exercised).
- Any new security tests added and threat IDs covered.
