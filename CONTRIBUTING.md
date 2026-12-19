# Contributing to JARVIS

JARVIS is an open-source, local-first project. Contributions are welcome once the repository is ready for public collaboration; the license decision is still pending (see below).

## Read first

1. [AGENTS.md](AGENTS.md) — project rules and engineering workflow (applies to humans and coding agents).
2. [docs/PRD.md](docs/PRD.md) — what JARVIS is and the current MVP scope.
3. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/COMPONENT_BOUNDARIES.md](docs/COMPONENT_BOUNDARIES.md) — system design and boundaries.
4. [docs/DEVELOPMENT_WORKFLOW.md](docs/DEVELOPMENT_WORKFLOW.md) — quality gates and Git workflow.
5. [docs/SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md) — security expectations.
6. [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) — phase sequencing.

## Ground rules

- Work in small, reviewable changes. One roadmap phase or bounded task at a time.
- Do not contradict the baseline documentation silently; update docs with behaviour changes and record proposed baseline changes in [docs/BASELINE_REVIEW.md](docs/BASELINE_REVIEW.md).
- Never commit secrets, `.env` files, tokens, local databases, or credentials.
- Add or update tests with behaviour changes and report the exact commands and results you observed.
- Do not modify DAYMARK or access its database. DAYMARK integration goes through authenticated APIs only.
- Do not install external skills, plugins, or heavy dependencies without a recorded reason, source, version/commit, and license.
- Do not start application implementation (Phase 1+) until that phase is approved.

## Local checks (Phase 0)

```powershell
python scripts/check_docs.py
python scripts/validate_workspace.py
python scripts/test_hooks.py
```

## License and contributions

No license has been finalized yet. Before the first public release, a license must be approved and a `LICENSE` file added ([docs/RELEASE_STRATEGY.md](docs/RELEASE_STRATEGY.md)). Until then, do not assume a license for contributed code.

## Reporting security issues

Do not open a public issue. Follow [SECURITY.md](SECURITY.md).
