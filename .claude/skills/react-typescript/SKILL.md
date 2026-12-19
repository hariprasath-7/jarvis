---
name: react-typescript
description: Implement or review JARVIS frontend features with React, TypeScript, Vite, Tailwind CSS, and Vitest while preserving accessibility, explicit provider/mode state, and safe handling of untrusted content. Use for frontend work in approved phases (Phase 1+).
---

# React and TypeScript Engineering

## When to use

- Creating or changing files under `frontend/` (chat, provider settings, activity, later planner/memory/reminders surfaces).
- Reviewing frontend code for UX states, accessibility, and security.
- Note: Phase 0 has no frontend; if `frontend/` does not exist and Phase 1 is not approved, stop and confirm scope.

## Required documents to read

1. [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md) §4 — frontend areas; MVP builds only Chat, Provider Settings, basic Activity.
2. [docs/COMPONENT_BOUNDARIES.md](../../../docs/COMPONENT_BOUNDARIES.md) §3 — frontend boundaries and responsibilities.
3. [docs/FEATURE_SPECIFICATIONS.md](../../../docs/FEATURE_SPECIFICATIONS.md) — feature states/acceptance criteria (F-01–F-05).
4. [docs/API_CONVENTIONS.md](../../../docs/API_CONVENTIONS.md) — API/SSE/error conventions to consume.
5. [docs/TECH_STACK.md](../../../docs/TECH_STACK.md) — React/Vite/Tailwind/Vitest/TypeScript compatibility (TS 6.0.3 recommendation).
6. [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) — secrets, untrusted model output, cloud disclosure.
7. `.claude/rules/typescript-frontend.md`.

## Workflow

1. Confirm approved phase/scope; inspect existing frontend structure, package scripts, and tool config before editing. Do not invent scripts that are not in `package.json`.
2. Identify API contract/types from backend schemas/docs; keep types explicit and separate from UI state. Do not fabricate API fields.
3. Plan UI states: loading, empty, streaming, error/recoverable retry, cancelled, provider unavailable, not found. Show active provider, model, and mode from server data.
4. Implement in `features/<domain>/` (api client, hooks, components) using shared primitives from `components/`/`lib/`. Keep business logic/policy on the server.
5. Handle accessibility: semantic elements, labelled inputs, keyboard navigation, focus management, visible focus, sufficient contrast, reduced motion, accessible error announcements.
6. Security: no secrets in `VITE_*`, storage, or bundles; render model/retrieved content as text (no unsanitized HTML); cloud provider selection requires explicit disclosure/confirmation; never claim success before API confirms.
7. Write Vitest/RTL tests for critical flows and states (streaming, cancellation, provider error, approval UI when relevant). Use fake timers/mocks; no real network calls.
8. Run configured checks: `npm run lint`, `npm run typecheck`, `npm test -- --run`, `npm run build` (or actual scripts in `package.json`). Report exact commands/results.
9. Update docs/roadmap/changelog when behaviour changes; run `python scripts/check_docs.py` if docs changed.

## Constraints and safety rules

- Do not scaffold placeholder pages/modules outside the phase; MVP surfaces only unless later phase approved.
- Never put secrets or credentials in frontend; never call model providers directly from browser.
- Do not decide access control in UI; server remains authority for auth, approvals, and owner scoping.
- Do not use `dangerouslySetInnerHTML` on model/retrieved content; avoid vulnerable Markdown/HTML rendering without sanitization.
- Do not commit/push, install unapproved dependencies, or modify DAYMARK.
- If tooling isn't configured yet, report it; do not claim checks passed.

## Verification checklist

- [ ] Scope within approved phase; existing frontend conventions inspected.
- [ ] Provider/model/mode displayed from server state; cloud use explicit and disclosed.
- [ ] Loading/empty/streaming/error/cancel states implemented and tested.
- [ ] Accessibility basics checked for critical flow.
- [ ] Untrusted content rendered safely; no secrets in bundle/env.
- [ ] Lint/typecheck/tests/build run (or missing tooling reported) with observed results.
- [ ] Docs/roadmap/changelog updated; `scripts/check_docs.py` passes if docs changed.

## Expected deliverables

- Frontend implementation for approved scope with tests.
- Exact verification commands and observed results.
- Summary of files changed, UX/accessibility notes, and remaining work.
