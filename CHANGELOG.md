# Changelog

All notable changes to JARVIS are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning will follow Semantic Versioning once releases begin (see `docs/RELEASE_STRATEGY.md`).

## [Unreleased]

### Added — Phase 2.1 agent runtime and read-only tools (2026-12-19)

- Added modular tool system: `backend/app/tools/` with `Tool` interface/metadata, Pydantic input schemas, structured `ToolResult`, `ToolRegistry` (duplicate/invalid registration protection), and central `ToolExecutor` enforcing validation, permission/approval boundaries, and per-tool timeouts.
- Added read-only tools: safe AST-based `calculator`, `current_datetime` (local/UTC + optional timezone when available), and `text_analyzer` (word/character/sentence/paragraph/line/unique-word/average-length statistics).
- Added bounded `AgentRuntime` (`backend/app/agent/runtime.py`) using provider-native tool calling through the existing provider abstraction, multiple tool calls per turn, max tool calls/iterations limits, safe tool-result feedback, and provider fallback when tools are unsupported.
- Extended provider abstraction and Ollama adapter with streaming tool definitions/calls (`stream_with_tools`), tool result serialization, and native Ollama `/api/chat` tool schema.
- Added `ToolExecution` persistence and `TraceService` plus `GET /api/v1/conversations/{id}/tool-executions`; conversation detail now includes `tool_executions`.
- Integrated agent runtime into `ChatService` with SSE `tool_start`, `tool_result`, and `tool_error` events while preserving Phase 1.1 chat streaming, persistence, and errors.
- Updated frontend with tool activity panel, streamed tool event parsing, persisted trace loading, and tests; expanded backend tests to 67 and frontend tests to 7.
- Verified real Ollama runtime (`qwen2.5:1.5b`) calculator and datetime tool calls, trace persistence, and multi-turn conversation context.

### Added — Phase 1.1 core AI chat assistant (2026-12-19)

- Added `backend/` FastAPI application with configuration (`JARVIS_` env settings), SQLite/SQLAlchemy conversation and message persistence, structured error envelope, provider health/status endpoints, SSE streaming chat, and a model-provider abstraction with an Ollama `/api/chat` streaming adapter.
- Added `frontend/` React 19 + TypeScript + Vite + Tailwind CSS chat interface with JARVIS branding, streaming message rendering, conversation history list, new/clear conversation actions, provider/model/status visibility, Enter-to-send composer, loading/generation/error states, and responsive dark layout.
- Added backend tests (API, streaming, validation, errors, persistence, Ollama adapter) and frontend Vitest/Testing Library tests.
- Updated `.env.example` and `README.md` with local chat setup and configuration instructions.


### Added — Phase 0 engineering foundation

- Preserved the original project plan documents under `docs/` and added a baseline review (`docs/BASELINE_REVIEW.md`).
- Added detailed PRD, feature specifications, component boundaries, data architecture, API conventions, tech stack review, threat model, testing strategy, release strategy, environment report, DAYMARK discovery report, and agent workspace documentation.
- Added `AGENTS.md` and `CLAUDE.md` root instructions, scoped `.claude/rules/`, twelve reusable `.claude/skills/`, and four read-only specialist subagents.
- Added deterministic hooks for destructive shell command/PowerShell guarding, protected file-write guarding, secret-read guarding (Read/Grep/Glob), and documentation link checking.
- Added `.gitignore`, `.env.example`, `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, GitHub issue/PR templates, and an initial CI workflow proposal.
- Added stdlib-only verification scripts: `scripts/check_docs.py`, `scripts/validate_workspace.py`, `scripts/test_hooks.py`.

### Changed — Phase 0.1 audit remediation (2026-12-18)

- Made `scripts/test_hooks.py` cross-platform (Windows + Linux, including POSIX path regression cases) and expanded hook regression coverage to 165 tests.
- Hardened `guard_bash.py`: PowerShell environment/alias/pipeline/wrapper recursive-delete detection, interpreter/dd/secret-file protections, heredoc-aware parsing, `eval`/command-substitution/`xargs`/`find -delete` checks, and false-positive fixes (docs `.env` searches, localhost-piped Python, read-only DAYMARK git commands, dry-run `git clean`).
- Added `guard_secret_read.py` PreToolUse guard for `Read|Grep|Glob` secret paths; shared secret-path helpers in `_hook_common.py`.
- Configured `onFailure: "block"` for all PreToolUse security guards (fail closed) and `onFailure: "continue"` for the advisory PostToolUse docs check (ADR-016).
- Pinned CI actions to commit SHAs and set `persist-credentials: false` in `.github/workflows/ci.yml`.
- Ignored original local reference artifacts `JARVIS_Implementation_Plan.pdf` and `JARVIS_Markdown_Documentation.zip` via `.gitignore` without deleting/modifying them (ADR-017).
- Restored conversation archive as an explicit Phase 1 requirement; documented v0.1.0 scope interpretation and Phase 4 independence; updated tech-stack wording, DAYMARK discovery notes, environment snapshot notes, checker limitations, and hook documentation.
- Updated `docs/BASELINE_REVIEW.md` with the remediation record and phase 0.1 decisions; original baseline documents remain preserved.

### Changed — Phase 0.3 security remediation (2026-12-18)

- Hardened `guard_bash.py`: quote/escape-aware tokenization and chain splitting (single `&`, groups/braces, control bodies, redirections), command-prefix normalization, token-based wrapper parsing (`bash`/`sh`/`cmd`/`powershell`/`pwsh`, combined flags, option values), path-qualified/prefixed remote-pipe targets, pipeline `xargs`, heredoc/here-string execution-sink inspection, fail-closed recursion-depth denial, `find -delete` filter-order enforcement, `git clean --` option parsing, expanded secret-reader detection, and strict read-only DAYMARK Git validation plus copy/move direction handling.
- Expanded `guard_secret_read.py` in `_token_is_secret` for wildcard/directory secret patterns (`*.env`, `**/*.env`, `.ssh/*`, `**/.ssh/*`, `**/id_*`, `**/.aws/*`, `**/.gnupg/*`) while preserving safe templates and documentation-search checks.
- Protected `JARVIS_Implementation_Plan.pdf`, `JARVIS_Markdown_Documentation.zip`, `.claude/settings.json`, and the critical hook files from automated Edit/Write/NotebookEdit in `guard_file_write.py`; corrected its failure-path comment and documented the human-controlled maintenance procedure and symlink/TOCTOU limitation.
- Expanded `scripts/test_hooks.py` with S-01–S-07 regression cases (234 tests total) covering blocked and permitted behavior; no destructive command payloads are executed.
- Corrected documentation (AGENTS, README, AGENT_WORKSPACE, TESTING_STRATEGY, THREAT_MODEL, PRD, RELEASE_STRATEGY, DATA_ARCHITECTURE, BASELINE_REVIEW, IMPLEMENTATION_ROADMAP, DECISIONS) for hook limitations, hook counts, archive scope, and date-sensitive status statements.

### Changed — Phase 0.5 security hook remediation (2026-12-19)

- Hardened `guard_bash.py`: path-qualified prefix normalization by basename, BusyBox/Toybox applet handling, shell-wrapper parsing with case-insensitive PowerShell parameter abbreviations and `-Recurse:$true`/`$false` switch values, path-qualified/env/heredoc execution sinks, quote-aware heredoc scanning, `find -exec/-execdir/-ok/-okdir` inner destructive-command inspection, and `find -delete` OR/negation/grouping filter-order fixes.
- Expanded shell secret protection to full path components, directories, wildcards, redirects, reads/listings, copies, writes, and deletions, while preserving exact `.env.example`/`.sample`/`.template` copies and documentation searches.
- Added shell protected-write enforcement (redirects, copy/move/scp, deletes, `Set-Content`, `Add-Content`, `Out-File`, `tee`, `dd`, `sed -i`) for the reference artifacts and shared guardrail files, including `.claude/hooks/check_docs_hook.py`.
- Reworked DAYMARK mutation detection to track effective working directories across relative `cd` sequences (including `..`/`../daymark`), `git -C`, copy/move directions, redirects, and intervening commands while preserving read-only inspection and outbound copies.
- Made all three PreToolUse security hooks fail closed on empty, invalid JSON, missing required fields, and wrong-type hook input with explicit deny JSON and stderr diagnostics; added shared secret-path/protected-path helpers in `_hook_common.py`.
- Expanded `scripts/test_hooks.py` from 234 to 387 tests (Phase 0.5 F-01–F-11 regressions, denial-category assertions, malformed-input subprocess tests, neighboring bypass variants); broad Grep directory globs remain a documented residual limitation.
- Updated `docs/AGENT_WORKSPACE.md`, `docs/TESTING_STRATEGY.md`, `docs/THREAT_MODEL.md`, `AGENTS.md`, `SECURITY.md`, and `README.md` to describe implemented behavior and limitations accurately.

### Changed — Phase 0.7 protected-file guard remediation (2026-12-19)

- Closed F-12: copy/move detection now computes effective targets for directory destinations using source basenames, covering `cp`/`mv`/`Copy-Item`/`Move-Item` writes into `.claude`, `.claude/hooks`, and the repository root while preserving safe destinations and outbound read copies.
- Closed F-13: PowerShell path parameters now recognize case-insensitive colon-bound forms (`-Path:`, `-LiteralPath:`, `-FilePath:`, `-Destination:`) and recognized unambiguous abbreviations across protected writes, deletes, copies, and moves; recursive deletion of protected-project directories such as `.claude/hooks` is also denied.
- Added F-12/F-13 regression tests with protected-file denial-category assertions and safe neighboring cases; expanded `scripts/test_hooks.py` from 387 to 441 tests.
- Updated `docs/AGENT_WORKSPACE.md`, `docs/TESTING_STRATEGY.md`, `docs/THREAT_MODEL.md`, `AGENTS.md`, `SECURITY.md`, `README.md`, and `CHANGELOG.md` so documentation matches the implemented behavior and remaining heuristic limitations.

### Notes

- No application implementation exists yet.
- No license has been finalized; Apache-2.0 is a candidate pending approval.
- No Phase 0 commit has been created as of 2026-12-18, pending explicit approval.
