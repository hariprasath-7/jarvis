# Baseline Review — Preserved Source of Truth and Proposed Changes

**Review date:** 2026-12-18
**Last updated:** 2026-12-18 (Phase 0.3 audit remediation)
**Purpose:** Record how the original JARVIS project plan documents under `docs/` were treated, what changed (if anything), which changes are only proposed, and any terminology/scope tensions discovered during Phase 0 foundation work.

## 1. Baseline files and integrity

The original documentation was supplied as `docs/` in the repository and matches `JARVIS_Markdown_Documentation.zip` (`JARVIS_Project_Plan/`) byte-for-byte (the zip's `README.md` is stored in the repo as `docs/README.md`). SHA-256 prefixes of the original content:

| Original file | SHA-256 (first 16 hex) | Original bytes | Treatment in Phase 0 |
|---|---|---|---|
| `JARVIS_Project_Plan/README.md` → `docs/README.md` | `2872dea5097a8217` | 2611 | Original content preserved byte-for-byte as a prefix; Phase 0 addition section (companion documentation table and note) appended. |
| `docs/PRODUCT_SPEC.md` | `5f6ef51360966fd1` | 7923 | **Unmodified.** |
| `docs/ARCHITECTURE.md` | `ac3b3f64d12d1698` | 7058 | Original content preserved; Phase 3.3 DAYMARK connector foundation addendum appended (2026-12-20). |
| `docs/REPOSITORY_STRUCTURE.md` | `d8025dc8377f34bd` | 3058 | **Unmodified.** |
| `docs/IMPLEMENTATION_ROADMAP.md` | `470d7f4ca10845c1` | 7313 | Original content preserved; “Phase 0 status (2026-12-18)” section appended to keep status accurate. |
| `docs/SECURITY_AND_PRIVACY.md` | `3fd1fe5b8360077f` | 4059 | **Unmodified.** |
| `docs/DAYMARK_INTEGRATION.md` | `3ce84297c858b5ce` | 3679 | Original content preserved byte-for-byte as a prefix; Phase 3.2 verified-contract addendum and Phase 3.3 connector-foundation addendum appended (2026-12-20). |
| `docs/DEVELOPMENT_WORKFLOW.md` | `0fec7f811b97d975` | 2673 | **Unmodified.** |
| `docs/DECISIONS.md` | `d3efebc0905073a7` | 2772 | ADR-001..ADR-008 preserved; new ADRs ADR-009..ADR-020, a Phase 0 open-decisions note, Phase 0.1 audit-remediation decisions, and Phase 3.3 connector decisions appended. |

Original untracked inputs `JARVIS_Implementation_Plan.pdf` and `JARVIS_Markdown_Documentation.zip` were left untouched (not deleted, not modified, not committed). They are now explicitly ignored by Git via `.gitignore` (`/JARVIS_Implementation_Plan.pdf`, `/JARVIS_Markdown_Documentation.zip`) so duplicate reference copies are not swept into the initial commit while the original files remain intact on disk. The PDF was not parsed; the Markdown docs were treated as the baseline as instructed.

## 2. Changes made to baseline files (explicit record)

Only five baseline files were modified, each additively (existing text preserved):

1. **`docs/README.md`** — appended a "Phase 0 addition" section containing a companion-documentation table and a note pointing to `BASELINE_REVIEW.md` and `DECISIONS.md`. Original sections and original documentation-map rows are unchanged; original bytes are preserved as a prefix.
2. **`docs/DECISIONS.md`** — appended ADR-009 to ADR-020, a "Phase 0 decision status" note, Phase 0.1 audit-remediation decisions (ADR-016, ADR-017), and Phase 3.3 connector decisions (ADR-019 cryptography dependency, ADR-020 local owner scope + auth blocker). ADR-001..008 and the original "Open questions to resolve during Phase 0" list unchanged.
3. **`docs/IMPLEMENTATION_ROADMAP.md`** — appended a "Phase 0 status (2026-12-18)" table reflecting completed foundation work, pending approvals, and the fact that Phase 1 has not started, plus a Phase 0.1 clarification that Phase 4 planning can proceed on local/user-entered data while DAYMARK integration remains blocked, plus a Phase 3.3 status addendum. Original phases, tasks, exit criteria unchanged.
4. **`docs/DAYMARK_INTEGRATION.md`** — preserved original §§1–7 unchanged and appended a Phase 3.2 addendum recording verified DAYMARK contract status and a Phase 3.3 addendum recording the connector foundation implementation, contract, credential security, API, frontend, and limitations. No original contract requirement was weakened or removed.
5. **`docs/ARCHITECTURE.md`** — preserved original sections and appended a Phase 3.3 addendum describing the connector modules, shared GET-only client, AES-256-GCM credential boundary, API ownership boundary, and the outstanding multi-user authentication blocker.

No baseline requirement was deleted, weakened, or silently contradicted.

## 3. New companion documents (not replacements)

The following authority hierarchy applies:

1. Baseline docs in `docs/` remain normative for product vision, requirements, architecture, security, DAYMARK contract, roadmap, and decisions.
2. New companion docs elaborate without overriding:
   - `docs/PRD.md` (detailed PRD, traceable to `PRODUCT_SPEC.md`)
   - `docs/FEATURE_SPECIFICATIONS.md` (feature-level behaviour and acceptance criteria)
   - `docs/COMPONENT_BOUNDARIES.md` (elaborates `ARCHITECTURE.md` §3–§4)
   - `docs/DATA_ARCHITECTURE.md` (elaborates `ARCHITECTURE.md` §5, explicitly conceptual)
   - `docs/API_CONVENTIONS.md` (proposed conventions; `ARCHITECTURE.md` §6 endpoints remain illustrative/unimplemented)
   - `docs/TECH_STACK.md` (verified versions/compatibility; baseline direction unchanged)
   - `docs/THREAT_MODEL.md` (elaborates `SECURITY_AND_PRIVACY.md` §1)
   - `docs/TESTING_STRATEGY.md` (elaborates `DEVELOPMENT_WORKFLOW.md` §4 and `SECURITY_AND_PRIVACY.md` §9)
   - `docs/RELEASE_STRATEGY.md` (elaborates `DEVELOPMENT_WORKFLOW.md` §7 and roadmap release planning)
   - `docs/ENVIRONMENT_REPORT.md` (satisfies roadmap Phase 0 "environment report captured")
   - `docs/DAYMARK_DISCOVERY_REPORT.md` (satisfies roadmap Phase 0 "DAYMARK integration feasibility report completed")
   - `docs/AGENT_WORKSPACE.md` (documents `.claude/` setup, hooks, external skill evaluation)
3. If a companion doc is found to conflict with a baseline doc, the baseline wins until the change is recorded here and approved.

## 4. Proposed changes, unresolved tensions, and decisions requiring approval

None of the items below were applied by overriding baseline text; each is recorded as a proposal or resolved fact and needs human confirmation where noted.

| # | Topic | Observation / tension | Proposed resolution | Status |
|---|---|---|---|---|
| 1 | Phase naming | Phase 0 brief calls this "Phase 0: Engineering Foundation and Agent Workspace Setup"; baseline roadmap "Phase 0 — Product and environment discovery" is about discovery/baseline before coding. | Treat this pass as engineering-foundation work that also completes the discovery deliverables of roadmap Phase 0 (environment report, DAYMARK feasibility). It does **not** start roadmap Phase 1 application code. | Recorded; no baseline edit needed |
| 2 | API port | Baseline `DEVELOPMENT_WORKFLOW.md` example `uv run uvicorn app.main:app --reload` defaults to port 8000, but a live DAYMARK service occupies `127.0.0.1:8000` on this machine. | Use configurable `JARVIS_API_PORT=8001` default for JARVIS; update development workflow docs at Phase 1. Recorded as ADR-012 (Proposed). | **Pending approval** |
| 3 | Configuration format | Baseline said "decide initial local database and configuration format" in Phase 0; `.env.example` created with proposed `JARVIS_`-prefixed environment variables. No app reads them yet. | Environment variables (with `.env` local file, ignored by Git) and `JARVIS_` prefix; confirm names/defaults in Phase 1. ADR-011 (Proposed). | **Pending approval** (reversible; `.env.example` is a template) |
| 4 | License | Baseline: Apache-2.0 is a candidate, not approved; roadmap Phase 9 says choose license after reviewing dependencies/contribution goals; README says first release includes "permissive open-source license decision". | Keep undecided; **no `LICENSE` file added**. `README.md`, `CONTRIBUTING.md`, `RELEASE_STRATEGY.md` state rights reserved until a license is approved. | **Pending approval** |
| 5 | Python version | Baseline says select a supported stable Python version; dev machine has 3.14.6; latest packages advertise `>=3.10/3.11` and cp314 wheels exist for SQLAlchemy (others pure Python). Not installed/tested yet. | Develop on Python 3.14.6 with `requires-python >=3.12` (consistent with DAYMARK's verified baseline), lock and test in Phase 1; adjust if a transitive dependency blocks 3.14. ADR-013 (Proposed). | **Pending approval / verify in Phase 1** |
| 6 | TypeScript version | Latest TypeScript is 7.1.2, but current `typescript-eslint` 8.76.0 requires TypeScript `<6.1.0`. Baseline says inspect compatibility before finalizing. | Recommend TypeScript 6.0.3 for Phase 1 lint/typecheck compatibility; revisit TS 7 when lint tooling supports it. Documented in `TECH_STACK.md`; not an ADR yet (implementation detail). | Recommendation; confirm at Phase 1 |
| 7 | First cloud provider adapter | Baseline MVP requires at least one optional cloud adapter behind the provider interface; baseline open question lists "First cloud provider adapter, if any". | Keep requirement in PRD; do not choose provider without approval/research. This blocks MVP completion until decided. | **Open decision** |
| 8 | First web search provider | Baseline open question; free-tier and licensing terms must be reviewed. | Keep replaceable interface; decide in Phase 6 planning. | **Open decision** |
| 9 | DAYMARK readiness | Baseline said "Do not assume current DAYMARK authentication or multi-tenancy is complete"; discovery found **none exists** (no auth routes/middleware/dependencies, no user/owner fields, unauthenticated API running on port 8000). | Record gap in `DAYMARK_DISCOVERY_REPORT.md`; Phase 3 remains blocked on DAYMARK-side auth, ownership, scoped credentials/revocation, cross-user tests. Baseline contract unchanged as target. | Verified finding; integration blocked |
| 10 | "free-first" vs "local-first" | Phase 0 brief emphasizes local-first; baseline uses free-first/local-first wording. | Treat as compatible; PRD §6 states both and maps principles. No contradiction. | Resolved as terminology note |
| 11 | Repository structure | Baseline `REPOSITORY_STRUCTURE.md` shows a target tree including `backend/`, `frontend/`, `desktop/`, `LICENSE`, `CODE_OF_CONDUCT.md`, etc. | Do not create placeholder application directories or files not needed in Phase 0; root README clarifies target vs current. `CODE_OF_CONDUCT.md` and `LICENSE` deferred until public-collaboration/license decisions. | Recorded; no contradiction |
| 12 | Roadmap Phase 0 "baseline commit" | Baseline exit criteria include "Clean repository and baseline commit". | Per task instruction, **no commit created** without explicit approval (as of 2026-12-18). Git working tree contains Phase 0 files ready for review. | **Pending approval** |
| 13 | External skills | Task asks to research ecosystem and only install with provenance/license approval. | Reviewed official docs and `anthropics/skills`; **none installed**; recommendation recorded in `AGENT_WORKSPACE.md` §6. License at repo root ambiguous at inspected commit, so per-skill verification required before any future installation. | Recommendation; approval required to install |
| 14 | Hooks | Task asks to evaluate deterministic hooks without broad permissions or expensive post-edit tests. | Deterministic Python stdlib hooks in `.claude/settings.json`: command guard, file-write guard, secret-read guard (Read/Grep/Glob), and Markdown link check after edits. PreToolUse security guards use `onFailure: "block"`; docs check uses `continue`. No permissions granted; documented in `AGENT_WORKSPACE.md` (ADR-016). | Enabled in workspace; requires no special permissions; review welcome |
| 15 | `uv` version | Installed uv 0.5.9 is much older than latest 0.14.0 (Dec 2024 vs 2026). | Recommend `uv self update` (user action) before Phase 1 lock/install; not required for Phase 0. | Recommendation |
| 16 | DAYMARK DB/port coexistence | DAYMARK uses PostgreSQL on host port 5433 and API on 8000 (running). | JARVIS local default uses SQLite and proposed port 8001; if PostgreSQL later, use separate port/database (e.g., 5434). Do not touch DAYMARK services. | Recorded in environment report; port pending approval |
| 17 | Secret-at-rest encryption & retention | Baseline open security decisions; no architecture chosen. | Documented as required decisions before hosted/multi-user production in `THREAT_MODEL.md` and `RELEASE_STRATEGY.md`. | **Open decisions** |
| 18 | Supported OS matrix | Not defined in baseline. | Open decision; dev environment is Windows 10, CI proposal uses Ubuntu; macOS untested. | **Open decision** |
| 19 | v0.1.0 scope tension | Baseline `docs/README.md` initial-release summary omits the read-only tool registry and action-log foundation; baseline `PRODUCT_SPEC.md` §8 MVP scope includes them. | **Chosen interpretation:** `v0.1.0` follows the broader `PRODUCT_SPEC.md` §8 MVP scope = Phase 1 + Phase 2 foundation; baseline README list is treated as non-exhaustive and is not rewritten. Documented in `PRD.md` §12 and `RELEASE_STRATEGY.md` §2. | Recorded interpretation; pending human confirmation |
| 20 | Phase 0.1 audit remediation | Independent Phase 0 foundation audit returned APPROVED WITH FIXES (H-01–H-03, M-01–M-07, L-01–L-07). | Remediated in working tree: cross-platform hook tests; expanded PowerShell/secret/nested-command guards; new read-tool secret guard; fail-closed PreToolUse hooks; CI SHA pinning + `persist-credentials: false`; reference artifacts ignored; documentation corrections. No commit created. | Fixed pending human review |
| 21 | Phase 4 independence | Phase 3 DAYMARK read-only is blocked by missing DAYMARK auth/ownership; baseline roadmap lists Phase 3 before Phase 4. | JARVIS daily planning (Phase 4) may proceed using local or user-entered data while DAYMARK remains optional and blocked; appended clarification to `IMPLEMENTATION_ROADMAP.md`, noted in `PRD.md` J6/J7. | Recorded clarification |
| 22 | Phase 0.3 security remediation | Phase 0.2 audit found remaining hook parser/secret/DAYMARK/file-write gaps and stale docs. | Implemented S-01–S-07 protections/tests, documented heuristic limits and guardrail maintenance, corrected D-01–D-04; baseline documents remain preserved with original content intact. | Fixed pending human review |
| 23 | Phase 3.2 DAYMARK contract verification | Phase 3.1 left contract blocked. Read-only DAYMARK inspection (HEAD `58a118b` plus pre-existing dirty working tree) verified no auth, user/account ownership, external credentials/scopes/revocation, rate limits, CORS middleware, or TLS; existing task/project/milestone reads are unauthenticated/global. | Recorded evidence in `DAYMARK_DISCOVERY_REPORT.md` §8, appended addendum to `DAYMARK_INTEGRATION.md`, added ADR-018 recommending user-scoped read-only external credentials after DAYMARK changes. Readiness remains BLOCKED; no connector implemented. | Verified; blocked on DAYMARK |
| 24 | Phase 3.3 DAYMARK connector foundation | DAYMARK Phase 3.4 contract now available; JARVIS has no multi-user auth/session/CSRF, only implicit `LOCAL_OWNER_SCOPE`. | Implemented AES-256-GCM credential storage (`cryptography` dependency, ADR-019), GET-only client + validation, connection-management API on existing local owner scope via `require_owner_scope()` (ADR-020), frontend management UI, tests, docs. Documented multi-user auth/per-user ownership as an explicit blocker; no fake auth introduced. | Implemented for local single-user scope; multi-user auth blocked |
| 26 | Phase 3.4 bootstrap/rate-limit/migration refinement | Follow-up hardening pass clarified requirements for deliberate first-owner bootstrap, registration disabled by default, rate limiting, and safe legacy credential migration. | Added server-side `JARVIS_BOOTSTRAP_TOKEN` setup code (fail closed, constant-time compare), `rate_limit.py` per-IP in-process limiter for login/setup (429 + Retry-After, configurable), automatic atomic migration of unambiguous `owner_scope='local'` rows during initial bootstrap with idempotent helper, frontend Setup code field, tests and docs updates; ADR-023. | Implemented; tests and verification run |
| 27 | Phase 3.5 DAYMARK read-only retrieval | Phase 3.4 had secure connector credentials/auth but no retrieval endpoints or DAYMARK agent tools; docs contained the documented read-only external contract. | Implemented six authenticated GET-only retrieval endpoints with typed Pydantic validation, bounded pagination/filters, safe upstream error mapping, frontend `DaymarkDataPanel` browser with account/logout cache isolation, five read-only agent tools with server-propagated owner context (`tools/context.py`), mocked-upstream backend/frontend tests, and docs/ADR-024. No write operation or live DAYMARK verification. | Implemented; mocked-upstream tests and checks run; live smoke test pending |
| 25 | Phase 3.4 authentication and CSRF foundation | Phase 3.3 documented no JARVIS auth/sessions/CSRF and used implicit `LOCAL_OWNER_SCOPE`. | Added additive `users` and `user_sessions` tables, atomic setup, Argon2id (`argon2-cffi`, ADR-021), opaque hashed server-side sessions, HttpOnly cookie, session-bound CSRF header + origin checks, protected all private APIs, `require_owner_scope()` now returns authenticated user ID. Legacy `local` rows preserved and hidden; migration documented. Multi-user auth blocker from Phase 3.3 resolved for local accounts; retrieval tools still pending. | Implemented; tests updated |

## 5. Consistency checks performed

- All baseline files compared against the zip before changes; hashes recorded above.
- Relative Markdown links across all repository Markdown checked by `scripts/check_docs.py` (see final report for actual result).
- Workspace structure/frontmatter/hooks validated by `scripts/validate_workspace.py`; hook logic tested by `scripts/test_hooks.py`.
- Cross-doc terminology checked: "free-first"/"local-first" reconciled; "Phase 0" meaning clarified; DAYMARK endpoints consistently described as existing-but-unauthenticated external facts and not as JARVIS endpoints; JARVIS illustrative endpoints consistently marked unimplemented; license consistently described as pending.
- No application implementation was created; no placeholder `backend/`, `frontend/`, or `desktop/` directories exist.

## 6. How to update this record

When a baseline document is intentionally changed or a proposed decision is approved, update this file (date, item, decision, approver) and the relevant ADR/roadmap entry. Do not silently rewrite history.
