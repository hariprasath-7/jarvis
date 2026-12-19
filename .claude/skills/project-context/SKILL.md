---
name: project-context
description: Orient in JARVIS before any task by loading the documentation baseline, current phase status, applicable rules, and decisions pending approval. Use when starting any JARVIS task, resuming work, or deciding which document or skill governs a request.
---

# Project Context and Documentation Navigation

## When to use

- At the start of any JARVIS task, especially when the request is broad ("continue the project", "implement the next phase").
- When you need to know which document is authoritative for a requirement, or whether a decision is already approved.
- Before updating docs or planning a phase.

## Required documents to read

1. [AGENTS.md](../../../AGENTS.md) — canonical project rules and workflow.
2. [docs/PRD.md](../../../docs/PRD.md) — requirements, MVP vs later, open decisions.
3. [docs/IMPLEMENTATION_ROADMAP.md](../../../docs/IMPLEMENTATION_ROADMAP.md) — phase sequence and Phase 0 status.
4. [docs/DECISIONS.md](../../../docs/DECISIONS.md) — ADRs and pending proposals.
5. [docs/BASELINE_REVIEW.md](../../../docs/BASELINE_REVIEW.md) — proposed changes and approvals needed.
6. The topic document(s) for the task (architecture, security, testing, DAYMARK, etc.) found via [README.md](../../../README.md) documentation map or [docs/README.md](../../../docs/README.md).

## Workflow

1. Read the six sources above; note the current phase and whether the request touches a blocked area (e.g., DAYMARK integration, license, application code in Phase 0).
2. Identify the applicable `.claude/rules/` (always: documentation, security, testing, git; path-scoped: Python/TypeScript when those paths exist).
3. Select the specific skill(s) for the task from [docs/AGENT_WORKSPACE.md](../../../docs/AGENT_WORKSPACE.md) §4 and load them.
4. Check pending approvals in `docs/BASELINE_REVIEW.md` §4 and `docs/DECISIONS.md`. If the request would decide one (license, cloud provider, commit, port, dependency install), stop and ask the user.
5. Inspect repository state: `git status`, `git diff --stat`, and existing files relevant to the task. Baseline docs are preserved; do not assume implementation exists.
6. Identify constraints and forbidden actions (e.g., do not implement Phase 1 in Phase 0; do not modify DAYMARK; do not commit/push).
7. State a brief plan and proceed within the approved scope.

## Constraints and safety rules

- Do not silently contradict baseline docs; record proposed changes in `docs/BASELINE_REVIEW.md`.
- Do not invent endpoints, models, completed work, or verification results.
- Do not start application implementation unless the user has approved the relevant phase.
- Do not read or modify `D:\daymark\.env` or any secrets; do not modify `D:\daymark`.
- Do not install dependencies or external skills, and do not commit/push, without explicit approval.

## Verification checklist

- [ ] Current phase and scope confirmed from roadmap and user request.
- [ ] Applicable docs, rules, and skills identified and read.
- [ ] Pending decisions/blockers identified (or confirmed none apply).
- [ ] Repository state inspected before edits.
- [ ] Plan keeps changes within the requested scope.

## Expected deliverables

- A short orientation summary: applicable phase, governing documents, applicable rules/skills, constraints, pending decisions, and a proposed bounded plan.
