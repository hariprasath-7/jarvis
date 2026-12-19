# JARVIS

**Free-first, local-first, open-source, self-hostable personal AI assistant and productivity platform.**

JARVIS is designed to help people plan their days, research topics, manage projects, learn, remember useful context, receive reminders, and safely execute approved actions. It works independently, or integrates with DAYMARK through authenticated APIs.

> **Status: Phase 2.1 — bounded agent runtime with read-only tools implemented.**
> The repository contains a working FastAPI backend, React/TypeScript chat interface, local Ollama streaming, persistent conversations, and an agent runtime with registered read-only tools (`calculator`, `current_datetime`, `text_analyzer`), visible tool activity, and execution traces. It is an early MVP slice, not a complete `v0.1.0`; see [IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) for remaining Phase 1/2 work and later phases.

## Why JARVIS

- **User-owned and local-first.** Ollama-powered local inference is a first-class mode; no paid API or hosted account is required for the core experience.
- **No surprise costs or silent cloud switching.** Cloud providers are optional and only used when explicitly configured. JARVIS never silently switches from local to paid cloud inference.
- **Human control over actions.** A bounded agent runtime, explicit tool permissions, approvals for consequential writes, and an auditable action history.
- **More than a chatbot.** The long-term product includes planning, research with citations, reviewable memory, reminders, focus sessions, learning support, project intelligence, and workflow automation — sequenced across the roadmap, not all in MVP.
- **Useful without DAYMARK.** DAYMARK is an optional productivity integration. JARVIS connects only through authenticated DAYMARK APIs, never its database.
- **Open-source quality.** Reproducible setup, tests, security reporting, portable configuration, and documentation that evolves with the code.

Full foundational requirements are in [docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md) and [docs/PRD.md](docs/PRD.md).

## Current status (Phase 0)

Completed in this foundation pass:

- Planning baseline preserved and reviewed ([docs/BASELINE_REVIEW.md](docs/BASELINE_REVIEW.md)).
- Detailed PRD, feature specs, architecture companions, security threat model, data and API conventions, testing strategy, release strategy, and ADR updates.
- Environment report and read-only DAYMARK discovery report.
- Coding-agent workspace: [AGENTS.md](AGENTS.md), [CLAUDE.md](CLAUDE.md), `.claude/rules/`, `.claude/skills/`, `.claude/agents/`, and deterministic hooks.
- Repository hygiene: `.gitignore` (including ignored local PDF/ZIP reference inputs), `.env.example`, issue/PR templates, SHA-pinned minimal CI workflow proposal, and stdlib-only verification scripts.
- Phase 0.1 audit remediation: cross-platform hook tests, expanded PowerShell/secret/nested-command guards, Read/Grep/Glob secret-read guard, fail-closed PreToolUse hooks, and documentation consistency fixes ([CHANGELOG.md](CHANGELOG.md)).
- Phase 0.3 audit remediation: strengthened shell segmentation/wrapper/heredoc/recursion parsing, secret wildcard/directory and shell-reader coverage, strict DAYMARK read-only Git validation, `find`/`git clean` parsing, protected reference artifacts and guardrail files, and expanded cross-platform regression tests (234 tests). Hook limitations are documented in [docs/AGENT_WORKSPACE.md](docs/AGENT_WORKSPACE.md); hooks are heuristics, not a sandbox.
- Phase 0.5 audit remediation: path-qualified/prefix/BusyBox/Toybox and PowerShell abbreviation/switch handling, `find` action and OR/negation delete parsing, full-path secret directory/wildcard/write/delete coverage, shell protected-write enforcement, relative DAYMARK cwd tracking, quote-aware heredoc parsing, fail-closed malformed hook input, and expanded cross-platform regression tests (387 tests). Broad Grep directory globs remain a documented residual limitation; hooks are heuristics, not a sandbox ([docs/AGENT_WORKSPACE.md](docs/AGENT_WORKSPACE.md)).
- Phase 0.7 protected-file guard remediation: directory-destination copy/move effective targets and PowerShell colon-bound path parameters (`-Path:`, `-LiteralPath:`, `-FilePath:`, `-Destination:`) are now checked against protected guardrail/reference files; regression suite expanded to 441 tests. Hooks remain heuristics, not a sandbox.

- Phase 1.1 core AI chat assistant: FastAPI backend (`backend/`) with SQLite conversation persistence, Ollama streaming provider adapter, structured errors/SSE events; React/TypeScript/Vite/Tailwind frontend (`frontend/`) with JARVIS chat UI, conversation history, provider status, clear/new conversation, loading/error states; 17 backend tests + 5 frontend tests.
- Phase 2.1 agent runtime and tools: modular tool registry and central executor with strict validation, read-only permission/approval boundary, timeouts, bounded tool calls/iterations, execution trace persistence, SSE tool events, and visible frontend tool activity for `calculator`, `current_datetime`, and `text_analyzer`. Verified with deterministic tests (67 backend, 7 frontend) and a real local Ollama tool-calling run.

Not yet done (requires approval or later phases):

- No memory, planner, reminders, research, workflow automation, or DAYMARK integration implementation yet.
- No license has been selected; there is intentionally no `LICENSE` file yet. Apache-2.0 is a candidate, **not** an approved decision ([docs/DECISIONS.md](docs/DECISIONS.md)).
- No commit has been created for Phase 0 work (status as of 2026-12-18).
- DAYMARK connector is blocked until DAYMARK provides authenticated, user-scoped APIs ([docs/DAYMARK_DISCOVERY_REPORT.md](docs/DAYMARK_DISCOVERY_REPORT.md)).

## Quick start — local chat (Phase 1.1)

Prerequisites: Python 3.12+ with `uv`, Node.js 20.19+/22.12+, npm, and a running Ollama instance with at least one model installed.

```powershell
# 1. Configure local Ollama (copy .env.example to .env and set the model)
Copy-Item .env.example .env
# Edit .env: set JARVIS_OLLAMA_MODEL to an installed model, e.g. qwen2.5:1.5b
# List models with: ollama list

# 2. Backend (default http://127.0.0.1:8001)
cd backend
uv sync --extra dev
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8001

# 3. Frontend (separate terminal, http://127.0.0.1:5173)
cd frontend
npm install
npm run dev
```

The frontend proxies `/api` to the backend on port 8001. The active provider (`Ollama`) and configured model are shown in the chat header. When the model chooses a tool, JARVIS streams `tool_start`/`tool_result`/`tool_error` events and displays tool activity in the chat workspace; tool execution traces are stored with the conversation. If Ollama is stopped, the model is missing, or `JARVIS_OLLAMA_MODEL` is unset, the UI shows an explicit status/error and restores the input where possible. JARVIS never silently switches to a cloud provider.

Tests:

```powershell
cd backend; uv run --extra dev pytest
cd ..\frontend; npm test
```

Key environment variables (see [.env.example](.env.example)):

- `JARVIS_OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`)
- `JARVIS_OLLAMA_MODEL` (required; no model name is hardcoded in application code)
- `JARVIS_OLLAMA_TIMEOUT_SECONDS` (default `120`)
- `JARVIS_AGENT_MAX_TOOL_CALLS` (default `5`) / `JARVIS_AGENT_MAX_ITERATIONS` (default `4`)
- `JARVIS_DATABASE_URL` (default `sqlite:///./data/jarvis.db`)
- `JARVIS_API_HOST` / `JARVIS_API_PORT` (default `127.0.0.1` / `8001`)
- `JARVIS_CORS_ORIGINS` (comma-separated local frontend origins)
- `VITE_API_BASE_URL` (public frontend API base, default `/api/v1`)

## Documentation map

The original project documents under `docs/` are the **baseline source of truth**. New documents build around them and record any proposed changes in [docs/BASELINE_REVIEW.md](docs/BASELINE_REVIEW.md).

| Document | Purpose |
|---|---|
| [docs/README.md](docs/README.md) | Original project overview and documentation index |
| [docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md) | Baseline product vision, users, capabilities, MVP scope |
| [docs/PRD.md](docs/PRD.md) | Detailed PRD with requirement IDs, journeys, NFRs, acceptance criteria |
| [docs/FEATURE_SPECIFICATIONS.md](docs/FEATURE_SPECIFICATIONS.md) | Feature-level behaviour, permissions, errors, acceptance criteria |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Baseline system design and component responsibilities |
| [docs/COMPONENT_BOUNDARIES.md](docs/COMPONENT_BOUNDARIES.md) | Ownership, dependency rules, interfaces, isolation boundaries |
| [docs/DATA_ARCHITECTURE.md](docs/DATA_ARCHITECTURE.md) | Conceptual entities, ownership scoping, migrations, retention |
| [docs/API_CONVENTIONS.md](docs/API_CONVENTIONS.md) | Proposed REST/SSE conventions, errors, auth, versioning |
| [docs/TECH_STACK.md](docs/TECH_STACK.md) | Verified versions, compatibility, alternatives, recommendations |
| [docs/SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md) | Baseline security and privacy requirements |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) | Assets, actors, trust boundaries, threats and mitigations |
| [docs/DAYMARK_INTEGRATION.md](docs/DAYMARK_INTEGRATION.md) | Baseline integration contract and discovery requirements |
| [docs/DAYMARK_DISCOVERY_REPORT.md](docs/DAYMARK_DISCOVERY_REPORT.md) | Read-only findings from the existing DAYMARK repository |
| [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) | Phased delivery plan and current Phase 0 status |
| [docs/RELEASE_STRATEGY.md](docs/RELEASE_STRATEGY.md) | Versioning, v0.1.0 scope, release gates, distribution |
| [docs/DEVELOPMENT_WORKFLOW.md](docs/DEVELOPMENT_WORKFLOW.md) | Local setup, quality gates, Git and contribution workflow |
| [docs/TESTING_STRATEGY.md](docs/TESTING_STRATEGY.md) | Test levels, security suite, fixtures, CI proposal |
| [docs/DECISIONS.md](docs/DECISIONS.md) | ADR log (ADR-001 to ADR-008 baseline, new ADRs appended) |
| [docs/ENVIRONMENT_REPORT.md](docs/ENVIRONMENT_REPORT.md) | Verified local toolchain, hardware, services, ports |
| [docs/AGENT_WORKSPACE.md](docs/AGENT_WORKSPACE.md) | How `.claude/` rules, skills, subagents, and hooks work |
| [docs/BASELINE_REVIEW.md](docs/BASELINE_REVIEW.md) | Baseline preservation record, proposed changes, open conflicts |
| [docs/REPOSITORY_STRUCTURE.md](docs/REPOSITORY_STRUCTURE.md) | Target repository layout (target, not current state) |

## Repository layout (current vs target)

Current Phase 0 contents:

```text
jarvis/
├── README.md, AGENTS.md, CLAUDE.md, CONTRIBUTING.md, SECURITY.md, CHANGELOG.md
├── .env.example, .gitignore
├── .github/                 # issue/PR templates and initial CI proposal
├── .claude/                 # rules, skills, subagents, hooks, settings
├── docs/                    # baseline and Phase 0 documentation
└── scripts/                 # stdlib-only verification tooling
```

The target application layout (`backend/`, `frontend/`, `desktop/`, `e2e/`) is defined in [docs/REPOSITORY_STRUCTURE.md](docs/REPOSITORY_STRUCTURE.md). Those directories are intentionally **not** created yet.

## Quick start (Phase 0 checks)

The application is not runnable yet. To verify the documentation and agent workspace with Python 3.12+ (3.14.6 verified):

```powershell
python scripts/check_docs.py
python scripts/validate_workspace.py
python scripts/test_hooks.py
```

All three are stdlib-only and safe to run offline.

## Working on JARVIS

- Read [AGENTS.md](AGENTS.md) before contributing or running a coding agent.
- Follow the workflow in [docs/DEVELOPMENT_WORKFLOW.md](docs/DEVELOPMENT_WORKFLOW.md) and the agent workspace guide in [docs/AGENT_WORKSPACE.md](docs/AGENT_WORKSPACE.md).
- Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## License

No license has been finalized. Apache-2.0 is a candidate under review; see open questions in [docs/DECISIONS.md](docs/DECISIONS.md). Until a license is approved and a `LICENSE` file is added, all rights are reserved by default.
