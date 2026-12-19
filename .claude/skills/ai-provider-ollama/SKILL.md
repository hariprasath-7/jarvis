---
name: ai-provider-ollama
description: Implement or review JARVIS AI provider integration, including the provider interface, Ollama local adapter, optional cloud adapters, streaming, health checks, errors, and explicit provider selection. Use for provider/model configuration and inference work (Phase 1+).
---

# AI Provider Integration and Ollama

## When to use

- Designing, implementing, or reviewing the provider interface or Ollama adapter.
- Adding an optional cloud provider adapter (only after a provider is approved) or provider settings/health/status behaviour.
- Investigating streaming, cancellation, timeouts, tool-call representation, usage metadata, or provider errors.

## Required documents to read

1. [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md) §3 "Provider interface" — required contract capabilities.
2. [docs/COMPONENT_BOUNDARIES.md](../../../docs/COMPONENT_BOUNDARIES.md) §2.1 — provider boundary and forbidden dependencies.
3. [docs/PRD.md](../../../docs/PRD.md) §8.1 and [docs/FEATURE_SPECIFICATIONS.md](../../../docs/FEATURE_SPECIFICATIONS.md) F-01/F-03 — requirements and acceptance criteria.
4. [docs/ENVIRONMENT_REPORT.md](../../../docs/ENVIRONMENT_REPORT.md) — Ollama version/models observed; port; hardware limits.
5. [docs/TECH_STACK.md](../../../docs/TECH_STACK.md) — Python HTTP/client options and compatibility.
6. [docs/SECURITY_AND_PRIVACY.md](../../../docs/SECURITY_AND_PRIVACY.md) §3, §5, §7 and [docs/THREAT_MODEL.md](../../../docs/THREAT_MODEL.md) T-03, T-05, T-09, T-11 — secret, injection, provider-switch, and resource risks.
7. [docs/API_CONVENTIONS.md](../../../docs/API_CONVENTIONS.md) §4, §6 — SSE and provider endpoint conventions.

## Workflow

1. Confirm approved scope (Phase 1 provider foundation). Inspect existing provider/config code; if absent, confirm Phase 1 is approved before creating files.
2. Define/extend the internal provider contract with: model listing/selection where supported, chat completion, streaming, tool-call representation where supported, health check, usage metadata when available. Keep it adapter-agnostic.
3. Implement Ollama adapter using configurable base URL and model from typed settings (no hardcoded machine paths/model names). Normalize errors: unreachable, timeout, missing model, invalid response. Propagate cancellation.
4. Cloud adapter (only if approved/selected): keep credentials server-side; explicit selection only; surface provider/model/known usage or cost info; never fall back from local automatically; never log keys or include them in errors.
5. Enforce timeouts and output limits; handle malformed/streaming errors without fabricating success; verify final persistence before completion event.
6. Treat model output as untrusted; do not parse/act on tool calls without registry/policy validation (later phase).
7. Write tests with a fake provider and fake HTTP transport for Ollama (success, stream, cancel, timeout, offline, missing model). Do not call real cloud APIs; avoid requiring live Ollama in unit tests. Optionally document manual live check commands separately.
8. Run configured lint/format/tests; report exact commands and actual output. Update docs/roadmap/changelog for behaviour changes.

## Constraints and safety rules

- Never silently switch providers or send data to a cloud provider without explicit user configuration/selection.
- Never hardcode secrets, base URLs with credentials, machine-specific paths, or a single model name in code.
- Do not decide the first cloud provider on your own; it is an open decision in `docs/DECISIONS.md`.
- Do not grant tools/provider switching authority to model output.
- Respect hardware: do not add heavy services or load multiple models concurrently by default.
- Do not commit/push or modify DAYMARK.

## Verification checklist

- [ ] Provider interface covers baseline contract capabilities with normalized errors/usage where available.
- [ ] Ollama adapter uses config; local mode works with no cloud credential; cloud requires explicit selection.
- [ ] Streaming, cancellation, timeout, offline, and missing-model paths tested with fakes.
- [ ] Secrets absent from logs/errors/responses; active provider/model recorded safely.
- [ ] Tests/lint/format actually run and reported.
- [ ] Docs/roadmap/changelog updated; `scripts/check_docs.py` passes if docs changed.

## Expected deliverables

- Provider interface/adapter implementation and configuration wiring for approved scope.
- Fake-provider tests covering success and failure paths.
- Verification log, provider/config notes, and any pending decisions (e.g., cloud provider selection).
