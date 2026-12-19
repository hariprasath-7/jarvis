## Summary

<!-- What changed and why? Keep it short and link the relevant phase/requirement or issue. -->

## Scope

- Phase / requirement IDs (PRD / feature spec):
- Related issue:

## Changes

<!-- List key files/modules changed. -->

## Verification (required)

List the exact commands you ran and the observed results (pass/fail counts). Do not claim tests passed without running them.

```text
python scripts/check_docs.py
python scripts/validate_workspace.py
python scripts/test_hooks.py
```

Additional checks (backend/frontend commands once they exist):

```text
```

Not run / skipped (with reason):

## Documentation checklist

- [ ] Relevant docs updated (PRD/feature spec/architecture/roadmap/CHANGELOG as applicable).
- [ ] Baseline documents preserved; any change recorded in `docs/BASELINE_REVIEW.md` and/or ADR added.
- [ ] No invented APIs, models, or completed work.

## Safety checklist

- [ ] No secrets, `.env` files, credentials, local databases, or generated artifacts included.
- [ ] No DAYMARK repository/database changes; integration remains API-only.
- [ ] Security/privacy implications reviewed (owner scoping, untrusted content, tool approvals, no silent cloud switching).
- [ ] No unrelated or out-of-phase changes.
- [ ] No forced commit/push or history rewrite.
