# JARVIS

**Free-first, open-source, self-hostable personal AI productivity and research assistant.**

JARVIS is designed to help people plan their days, research topics, manage projects, learn, remember useful context, receive reminders, and safely execute approved actions. It can operate independently or integrate with DAYMARK as a productivity system.

## Product principles

1. **Free-first:** no mandatory subscription, paid API, or hosted JARVIS account for core self-hosted use.
2. **Local-first, hybrid-capable:** local models through Ollama are a first-class option; cloud providers are optional.
3. **Useful without DAYMARK:** DAYMARK is a major integration, not a hard dependency.
4. **User-owned data:** clear export, deletion, retention, and provider controls.
5. **Human control:** consequential actions require approval; permissions are explicit.
6. **Reliable over impressive:** verify tool results, persist jobs, log actions, and recover from failures.
7. **Open-source quality:** reproducible setup, tests, documentation, security reporting, and portable configuration.

## Documentation map

| File | Purpose |
|---|---|
| `docs/PRODUCT_SPEC.md` | Product vision, users, requirements, boundaries |
| `docs/ARCHITECTURE.md` | System design and component responsibilities |
| `docs/REPOSITORY_STRUCTURE.md` | Proposed repository tree and module ownership |
| `docs/IMPLEMENTATION_ROADMAP.md` | Phases, sequencing, deliverables, exit criteria |
| `docs/SECURITY_AND_PRIVACY.md` | Tenant isolation, permissions, secrets, audit, threat controls |
| `docs/DAYMARK_INTEGRATION.md` | Safe integration contract and discovery work |
| `docs/DEVELOPMENT_WORKFLOW.md` | Local setup, quality gates, Git and contribution workflow |
| `docs/DECISIONS.md` | Initial architecture decisions and assumptions |

## Status

This is the **planning baseline**, not a claim that the implementation already exists. Verify the current DAYMARK authentication model, API contracts, database models, and deployment assumptions before implementing its connector. Keep JARVIS in its own repository; do not place its source inside `D:\daymark`.

## Initial release target

The first public milestone should be a small, dependable `v0.1.0`:

- Install and run locally.
- Configure Ollama or an optional cloud provider.
- Chat with a persisted conversation.
- Stream model output.
- Show provider/model and basic usage information.
- Export or delete local conversation data.
- Include tests, setup documentation, and a permissive open-source license decision.

Do not attempt every specialist feature in the first release.

## Phase 0 addition (2026-12-18)

Original content above is preserved. Phase 0 engineering-foundation work preserved this baseline, added companion documents (listed below), and recorded all additive changes, proposed amendments, and pending decisions in `docs/BASELINE_REVIEW.md`. No application code exists yet; DAYMARK integration discovery is recorded in `docs/DAYMARK_DISCOVERY_REPORT.md` and is blocked on missing DAYMARK authentication/user isolation.

### Companion documentation additions

| File | Purpose |
|---|---|
| `docs/PRD.md` | Detailed PRD with requirement IDs, journeys, NFRs, acceptance criteria |
| `docs/FEATURE_SPECIFICATIONS.md` | Feature-level behaviour and acceptance criteria |
| `docs/COMPONENT_BOUNDARIES.md` | Ownership, dependency rules, and interface expectations |
| `docs/DATA_ARCHITECTURE.md` | Conceptual entities, ownership scoping, migrations, retention |
| `docs/API_CONVENTIONS.md` | Proposed REST/SSE conventions and error/auth standards |
| `docs/TECH_STACK.md` | Verified tool/library versions, compatibility, alternatives |
| `docs/THREAT_MODEL.md` | Assets, actors, trust boundaries, threat register |
| `docs/DAYMARK_DISCOVERY_REPORT.md` | Read-only findings from the existing DAYMARK repository |
| `docs/ENVIRONMENT_REPORT.md` | Verified local toolchain, hardware, services, ports |
| `docs/TESTING_STRATEGY.md` | Test levels, security test suite, fixtures, CI proposal |
| `docs/RELEASE_STRATEGY.md` | Versioning, v0.1.0 scope, release gates, distribution |
| `docs/AGENT_WORKSPACE.md` | `.claude/` rules, skills, subagents, hooks, external skill evaluation |
| `docs/BASELINE_REVIEW.md` | Baseline integrity, additive changes, proposed changes, open decisions |
