# Documentation Rules

- The original baseline documents in `docs/` are the source of truth: `PRODUCT_SPEC.md`, `ARCHITECTURE.md`, `REPOSITORY_STRUCTURE.md`, `IMPLEMENTATION_ROADMAP.md`, `SECURITY_AND_PRIVACY.md`, `DAYMARK_INTEGRATION.md`, `DEVELOPMENT_WORKFLOW.md`, the original ADR-001..008 entries in `DECISIONS.md`, and the original content of `docs/README.md`.
- Never silently contradict the baseline. If a requirement must change, record the proposed change in [docs/BASELINE_REVIEW.md](../../docs/BASELINE_REVIEW.md) and add/update an ADR in [docs/DECISIONS.md](../../docs/DECISIONS.md); wait for approval before overriding baseline behaviour.
- Do not invent existing API endpoints, authentication capabilities, database models, or completed work. Mark unverified assumptions clearly as assumptions.
- Keep detailed requirements in `docs/`; do not duplicate large instructions across README, AGENTS, rules, and skills — link instead.
- Update relevant documentation and changelog when behaviour, setup, configuration, or architecture changes. Keep roadmap status accurate ([docs/IMPLEMENTATION_ROADMAP.md](../../docs/IMPLEMENTATION_ROADMAP.md)).
- New markdown links must be relative and point to existing files. Run `python scripts/check_docs.py` after documentation edits.
- Preserve ignored local reference inputs (`JARVIS_Implementation_Plan.pdf`, `JARVIS_Markdown_Documentation.zip`) unless the user asks otherwise; do not stage them.
- Write clearly and concisely; label proposals, decisions pending approval, and verified facts distinctly.
