---
name: documentation-maintenance
description: Update JARVIS documentation safely while preserving the baseline source of truth, maintaining navigation/links, roadmap status, changelog, and baseline review records. Use when adding or editing docs, fixing documentation drift, or reporting documentation consistency.
---

# Documentation Maintenance

## When to use

- Adding new docs or editing existing docs.
- Updating roadmap status, changelog, ADRs, or baseline review after implementation decisions.
- Checking links, consistency, or documentation drift across README/AGENTS/rules/skills.

## Required documents to read

1. [docs/BASELINE_REVIEW.md](../../../docs/BASELINE_REVIEW.md) — preserved baseline, additive changes, proposed amendments, pending approvals.
2. [docs/README.md](../../../docs/README.md) and root [README.md](../../../README.md) — navigation and current status.
3. [docs/PRD.md](../../../docs/PRD.md) and the baseline doc(s) relevant to the change (e.g., [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md), [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md), [docs/IMPLEMENTATION_ROADMAP.md](../../../docs/IMPLEMENTATION_ROADMAP.md)).
4. [docs/AGENT_WORKSPACE.md](../../../docs/AGENT_WORKSPACE.md) when touching `.claude/` docs/skills/rules.
5. `.claude/rules/documentation.md` and [CHANGELOG.md](../../../CHANGELOG.md).

## Workflow

1. Identify the authoritative source for the statement being changed; check for duplicated instructions that should link instead.
2. Preserve baseline content. To change baseline meaning, first record the proposal in `BASELINE_REVIEW.md` and add/update an ADR; do not silently rewrite requirements or status.
3. Update the right document: detailed requirements in `docs/`; root instructions concise with links; skills/rules focused tasks. Keep terminology consistent ("free-first, local-first", Phase 0 foundation vs roadmap Phase 0/1, DAYMARK endpoints as external unverified facts, JARVIS endpoints as unimplemented proposals).
4. Ensure status accuracy: roadmap status table, Phase 0 notes, CHANGELOG Unreleased section, README status; never claim tests/implementations that do not exist. Label verified vs proposed vs pending approval.
5. Use relative Markdown links that resolve from the current file. Do not link to files that do not exist (future paths shown as inline code, not links). Avoid absolute local paths unless quoting verified environment facts.
6. Run verification:
   - `python scripts/check_docs.py`
   - `python scripts/validate_workspace.py` (if `.claude/` or required files changed)
   - `python scripts/test_hooks.py` (if hooks/scripts changed)
7. Review the diff for unintended baseline edits, broken references, contradictions, or secrets. Report exact files changed and command results.

## Constraints and safety rules

- Never overwrite baseline docs or delete original content without explicit instruction; append/annotate and record changes.
- Never invent requirements, endpoints, completed work, or test results.
- Do not duplicate large blocks across files; link to canonical docs.
- Do not include secrets, real tokens, or local machine-specific sensitive config; environment report may include verified public tool versions/ports.
- Do not touch untracked user inputs (PDF/zip) or `D:\daymark`.
- Do not commit/push without approval.

## Verification checklist

- [ ] Baseline semantics preserved; any change recorded in `BASELINE_REVIEW.md` / ADR.
- [ ] Navigation updated (root README / docs/README) when docs added/renamed.
- [ ] Status claims accurate (no implementation/test claims beyond observed).
- [ ] Relative links resolve; no broken references.
- [ ] `python scripts/check_docs.py` passes (and workspace checks if applicable).
- [ ] Diff reviewed for secrets, unintended edits, and duplicated content.

## Expected deliverables

- Updated documentation and navigation/changelog/roadmap records.
- Verification command output summary.
- List of baseline-touching changes and any open decisions/conflicts.
