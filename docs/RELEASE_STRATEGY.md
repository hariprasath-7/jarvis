# JARVIS — Release Strategy

**Status:** Phase 0 planning draft. **No release exists.** Complements [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) and [DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md) §7.

## 1. Versioning and cadence

- **Semantic Versioning** once releases begin (`MAJOR.MINOR.PATCH`).
- First public milestone: **`v0.1.0`** — small, dependable local-first MVP (see [README.md](README.md) "Initial release target", [PRD.md](PRD.md) §12).
- Pre-1.0: minor versions may include breaking changes with clear changelog/migration notes; patch versions fix defects/security issues.
- Releases are phase-driven, not date-driven. Do not ship a phase before its exit criteria and quality gates pass.
- `CHANGELOG.md` follows Keep a Changelog; entries are updated as changes land, not only at release time.
- Git tags (`vX.Y.Z`) and GitHub Releases are created only when the release checklist passes and the user approves the release action.

## 2. Release scope map

| Release | Target scope | Roadmap phases |
|---|---|---|
| `v0.1.0` | Local install/config; Ollama + optional cloud adapter; persistent streaming chat; provider status/errors; basic read-only tool registry; action log foundation; conversation rename/archive/restore/export/delete; tests + docs | Phase 1 + Phase 2 foundation (per [PRODUCT_SPEC.md](PRODUCT_SPEC.md) §8) |
| Later `0.x` | DAYMARK read-only (after auth prerequisite), planner, DAYMARK writes, memory/research, reminders/focus, learning/workflows/project intelligence, desktop/advanced integrations | Phases 3–9 |

- DAYMARK integration is **not** a `v0.1.0` requirement and is blocked until DAYMARK provides authentication, user ownership, and user-scoped APIs ([DAYMARK_DISCOVERY_REPORT.md](DAYMARK_DISCOVERY_REPORT.md)).
- Exclusion list for MVP (`PRODUCT_SPEC.md` §8) remains in force unless an approved PRD/ADR change says otherwise.

**v0.1.0 scope interpretation (Phase 0.1):** The baseline `docs/README.md` initial-release summary lists chat, provider/model/usage display, export/delete, tests, docs, and a license decision, but does not mention the read-only tool registry or action-log foundation. Baseline `PRODUCT_SPEC.md` §8 MVP scope explicitly includes “Basic tool registry with read-only example tool” and “Action/event logging foundation.” JARVIS adopts the broader `PRODUCT_SPEC.md` §8 MVP scope for `v0.1.0` (Phase 1 + Phase 2 foundation), treating the README list as non-exhaustive. Baseline documents are not rewritten; this tension and chosen interpretation are recorded in [BASELINE_REVIEW.md](BASELINE_REVIEW.md) and remain pending human confirmation.

## 3. Pre-release gates (release checklist)

From [DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md) §7 and security requirements:

- [ ] **Scope:** release matches approved PRD/MVP scope; roadmap status accurate.
- [ ] **License:** license decision approved and `LICENSE` file added; third-party notices/dependency licenses reviewed. **Currently pending — blocks any public release.**
- [ ] **Clean install:** documented setup tested from a clean environment on declared supported platforms (OS matrix is an open decision; Windows 10 verified dev environment; Linux CI planned; macOS untested).
- [ ] **Config:** `.env.example` current, placeholders only; startup validation; no secrets committed; secret scanning clean.
- [ ] **Tests:** backend/frontend/tooling tests pass in CI; security test suite green; no skipped critical tests without justification.
- [ ] **Lint/type/build:** Ruff, ESLint, TypeScript typecheck, frontend production build, backend import/startup verification pass.
- [ ] **Migrations:** Alembic upgrade path verified (where DB schema exists); backup/restore or export/delete behaviour tested.
- [ ] **Security review:** exposed tools, provider config, auth/tenant isolation, approvals, prompt-injection handling, logging redaction reviewed; security-reviewer findings resolved or accepted with rationale.
- [ ] **Docs:** README, setup docs, API docs, known limitations, privacy/provider data-flow disclosure updated; documentation links checked.
- [ ] **Changelog:** release notes drafted, migration/upgrade notes included.
- [ ] **CI green** on declared supported platforms.
- [ ] **Approval:** maintainer/user explicitly approves commit, tag, and release publication.

## 4. Distribution and packaging

- **Primary (initial):** run from source using documented scripts (`uv` backend, `npm` frontend) with no Docker requirement. Ollama runs separately on the user's machine.
- **Docker (optional, later):** self-hosting convenience; not required for local development.
- **Desktop (later, Phase 9):** Tauri packaging after web app stabilizes; cross-platform install testing required.
- **Hosted deployment:** separate from the free self-hosted project; infrastructure costs are real and must not be confused with the free core. Hosted multi-user requires auth, tenant isolation, TLS, secret management, backups, monitoring, rate limits, and resolved secret-encryption/retention decisions before launch.

## 5. Branching, changes, and rollback

- `main` stays releasable; short feature branches; focused reviewable commits; no rewriting shared history without agreement.
- No commit or push without explicit user approval (Phase 0 and ongoing agent rules).
- Release tags are immutable; corrections ship as new patch versions.
- Deprecations documented in changelog/docs before removal; breaking changes require migration notes.
- Database migrations: prefer additive/reversible; data-destructive migrations require review, backup guidance, and release notes. Rollback strategy for hosted deployments documented before production.

## 6. Security releases

- Vulnerability reports handled privately per [SECURITY.md](../SECURITY.md).
- Security fixes prioritized; patch release with minimal disclosure until users can update, coordinated with reporter where appropriate.
- Supported versions table in `SECURITY.md` updated once releases exist.
- Dependency advisories reviewed each phase and before releases.

## 7. Current release blockers / open items

| Item | Status | Needed before |
|---|---|---|
| Application implementation | Not started (Phase 0 foundation only) | Any release |
| License selection (`LICENSE` file) | Pending approval (Apache-2.0 candidate) | Public release / accepting contributions |
| Supported OS matrix | Open decision | Public release / CI declaration |
| First cloud provider adapter choice | Open decision | MVP completion |
| First search provider choice | Open decision | Phase 6 |
| DAYMARK auth + user-scoped API | Missing in DAYMARK | Phase 3+ integration |
| Secret-at-rest encryption strategy (hosted) | Open decision | Hosted/multi-user production |
| Retention/deletion durations | Open decision | Production use |
| Phase 0 baseline commit | Pending explicit approval (status as of 2026-12-18) | Version control baseline |
