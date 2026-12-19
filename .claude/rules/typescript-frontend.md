---
paths:
  - "frontend/**/*.{ts,tsx,css}"
---

# TypeScript / React Frontend Rules

Applies when frontend code exists (Phase 1+). Read [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md) §4, [docs/COMPONENT_BOUNDARIES.md](../../docs/COMPONENT_BOUNDARIES.md) §3, [docs/FEATURE_SPECIFICATIONS.md](../../docs/FEATURE_SPECIFICATIONS.md), [docs/API_CONVENTIONS.md](../../docs/API_CONVENTIONS.md), and [docs/SECURITY_AND_PRIVACY.md](../../docs/SECURITY_AND_PRIVACY.md) before editing.

- Stack direction: React + TypeScript + Vite + Tailwind CSS v4; testing with Vitest. Confirm TypeScript version at Phase 1 (TypeScript 6.0.3 recommended due to `typescript-eslint` compatibility; see [docs/TECH_STACK.md](../../docs/TECH_STACK.md)).
- Use strict TypeScript. Avoid `any` unless justified and localized; define explicit API types separate from UI state.
- Keep domain code in `features/<domain>/` (API client, hooks, components, tests); shared primitives in `components/` and `lib/`. Do not put business logic or policy decisions in the UI — enforce server-side.
- Never place secrets or provider credentials in `VITE_*` env variables, browser storage, or bundles. `VITE_*` values are public.
- Show active provider, model, and operating mode from server responses. Make errors, loading, empty, streaming, cancellation, and provider-unavailable states explicit and recoverable.
- Never claim an action succeeded until the API confirms it. Do not switch providers or send data to cloud implicitly from the client.
- Treat model output and retrieved content as untrusted: render as text (no unsanitized `dangerouslySetInnerHTML`).
- Accessibility for critical flows: semantic HTML, labelled controls, keyboard operation, visible focus, sufficient contrast, respect reduced motion.
- Use backend auth/session mechanisms; never store or forward owner IDs to bypass server-side scoping.
- Add/update Vitest component/feature tests; run lint, typecheck, tests, and build once configured; report actual results.
