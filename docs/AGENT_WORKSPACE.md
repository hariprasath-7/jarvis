# JARVIS — Coding-Agent Workspace Guide

**Status:** Phase 0 workspace foundation (updated in Phase 0.1, Phase 0.3, Phase 0.5, and Phase 0.7 audit remediation). Explains the repository's `.claude/` setup, root instructions, hooks, and external-skill evaluation. Nothing here is part of the JARVIS application runtime.

## 1. Design principles

- **One canonical instruction set:** `AGENTS.md` holds project-wide rules for any coding agent. `CLAUDE.md` is concise and imports `AGENTS.md` (`@AGENTS.md`), so Claude Code loads both without duplicating content.
- **Detail lives in docs, not root instructions:** root instructions point to `docs/`, `.claude/rules/`, and `.claude/skills/`.
- **Always-on rules are short; task procedures are skills:** `.claude/rules/` loads every session (or when matching paths open); `.claude/skills/` loads only when invoked/relevant.
- **Read-only reviewers are subagents:** specialist reviews run with `Read, Grep, Glob` only so they cannot edit files.
- **Hooks are deterministic guardrails, not a sandbox:** they block specific dangerous actions and run a fast documentation link check; they do not grant new permissions.
- **No external skills installed:** see §6.

## 2. File map

```text
AGENTS.md                     Canonical cross-agent instructions
CLAUDE.md                     Claude Code entry point; imports @AGENTS.md
.claude/
├── settings.json             Hooks only (no broad permissions)
├── rules/
│   ├── documentation.md      Documentation/source-of-truth rules (always)
│   ├── python-backend.md     Python/FastAPI rules (paths: backend/**/*.py)
│   ├── typescript-frontend.md React/TS rules (paths: frontend/**/*.{ts,tsx,css})
│   ├── security.md           Security/privacy rules (always)
│   ├── testing.md            Testing/verification rules (always)
│   └── git-and-change-management.md  Git/change-discipline rules (always)
├── skills/                   12 reusable task workflows (SKILL.md each)
├── agents/                   4 read-only specialist subagents
└── hooks/
    ├── _hook_common.py       Shared stdin/JSON/path/secret helpers (stdlib only)
    ├── guard_bash.py         PreToolUse guard for Bash/PowerShell commands
    ├── guard_file_write.py   PreToolUse guard for Edit/Write/NotebookEdit
    ├── guard_secret_read.py  PreToolUse guard for Read/Grep/Glob secret access
    └── check_docs_hook.py    PostToolUse Markdown link check
```

Verification scripts live in `scripts/` (see §7), not in `.claude/`.

## 3. Scoped rules

| Rule | Loads | Purpose |
|---|---|---|
| `documentation.md` | Always | Preserve baseline docs; no silent contradictions; no invented endpoints/models; mark assumptions; update docs/roadmap/changelog; record baseline changes in `docs/BASELINE_REVIEW.md`; run docs check. |
| `python-backend.md` | Files matching `backend/**/*.py` | Typed Python/FastAPI standards, service-layer business logic, Pydantic schemas vs ORM, DI, UTC, parameterized SQL, migrations, error envelope, no secrets in logs. |
| `typescript-frontend.md` | Files matching `frontend/**/*.{ts,tsx,css}` | Strict TypeScript, accessible UI, visible provider/model/mode, loading/error/empty states, no secrets in `VITE_*`, no model HTML injection, Vitest tests. |
| `security.md` | Always | Server-side identity, owner scoping, untrusted model/web/tool content, exact-arg approvals, secret hygiene, no DAYMARK DB, localhost defaults, no silent cloud switching. |
| `testing.md` | Always | Tests with changes; run and report actual results; fakes for providers/DAYMARK; security tests; no real secrets in fixtures; deterministic time. |
| `git-and-change-management.md` | Always | Small changes, one phase/task, inspect before editing, no commit/push without approval, no history rewrite, never modify DAYMARK, review diff/status. |

Only these six rules were created; each has a distinct, active purpose. Add a rule only when a recurring, verifiable convention is not already covered by docs.

## 4. Reusable skills

All skills are project-specific. Each `SKILL.md` contains: name/description frontmatter, when to use, required documents to read, step-by-step workflow, constraints and safety rules, verification checklist, and expected deliverables. Skills do **not** declare `allowed-tools`, so they grant no temporary approvals.

| Skill | Use when | Primary phases |
|---|---|---|
| `project-context` | Starting any task; orienting in docs, rules, and current phase status | All |
| `repository-foundation` | Working on root repo hygiene, `.env.example`, `.gitignore`, CI, issue templates, docs checks | 0, 1, 9 |
| `architecture-and-adr` | Proposing/changing module boundaries, interfaces, data ownership, or significant technical choices; recording ADRs | All |
| `python-fastapi` | Implementing/reviewing backend APIs, services, persistence, migrations | 1+ |
| `react-typescript` | Implementing/reviewing frontend features, streaming UI, provider settings, accessibility | 1+ |
| `ai-provider-ollama` | Implementing/reviewing provider interface, Ollama adapter, optional cloud adapter, health/errors/streaming | 1+ |
| `agent-runtime-safety` | Implementing/reviewing bounded agent loop, tool registry, permissions, approvals, traces, limits | 2+ |
| `security-privacy-review` | Reviewing any change touching identity, data access, secrets, tools, approvals, external content, integrations | All |
| `testing-verification` | Planning/writing tests, running quality gates, reporting verification evidence | All |
| `daymark-integration` | Discovery, contract design, or implementation of DAYMARK connector/tools | 3, 5 |
| `documentation-maintenance` | Updating docs, baseline review, links, roadmap status, changelog | All |
| `git-workflow-review` | Reviewing diffs/status, preparing a commit message, checking change scope before user-approved commit/push | All |

Skill descriptions are intentionally specific so Claude can select them automatically; invoke explicitly with `/<skill-name>` (e.g., `/project-context`) when needed.

## 5. Specialist subagents

All four are **read-only** (`tools: Read, Grep, Glob`) and return structured findings; they do not edit files or run commands. Use the main conversation or skills to apply fixes.

| Agent | Narrow responsibility | Key outputs |
|---|---|---|
| `software-architect` | Checks a proposal/change against architecture boundaries, ADRs, roadmap sequencing, and component ownership | Verdict, findings with severity + evidence, boundary/ADR impact, open questions |
| `security-reviewer` | Reviews against security/privacy requirements and threat model (T-01..T-22): tenancy, secrets, tools/approvals, prompt injection, SSRF, logging | Scope, findings with severity + threat ID + evidence + required fix, missing security tests, residual risk, blocking yes/no |
| `test-quality-reviewer` | Reviews test plans/coverage/reports for requirement traceability, missing edge/security cases, determinism/flakiness | Coverage gaps, missing tests, determinism concerns, verification commands to run, verdict |
| `documentation-reviewer` | Reviews docs for internal consistency, baseline preservation, broken links/stale claims, requirement traceability | Docs checked, broken/stale items, conflicts with exact refs, proposed edits, verdict |

No other project subagents are created. Global user-level agents (`impeccable-*`) exist on the machine for unrelated frontend design tasks and are not part of JARVIS.

## 6. External skills evaluation

Research performed 2026-12-18 using official documentation and repository metadata:

- Claude Code official docs: `https://code.claude.com/docs/en/skills`, `/hooks`, `/sub-agents`, `/memory` (skill/hook/subagent/rules formats).
- Anthropic public skills repository: `https://github.com/anthropics/skills` (commit `c82f95bc9d46711013adb11f692bcd915f559ce0`, committed 2026-12-04). The repository contains example and document skills (`docx`, `pdf`, `pptx`, `xlsx`, `skill-creator`, `frontend-design`, `mcp-builder`, `webapp-testing`, etc.), a skill template, and a pointer to the Agent Skills specification at <https://agentskills.io/specification>.
- License provenance: the GitHub repository listing describes the project as Apache-2.0 for most skills; however, the repository root at that commit has no top-level license file detected via the GitHub API or `raw.githubusercontent.com/anthropics/skills/main/LICENSE.txt` (404). `skills/skill-creator/LICENSE.txt` is Apache License 2.0. Therefore per-skill license must be verified before copying any external skill content. The README describes skills as demonstration/educational examples whose behaviour may differ from Claude's built-in capabilities.
- Local environment observation: Claude Code v2.1.352 is installed and an official plugin marketplace (`anthropics/claude-plugins-official`) is cached under `~/.claude/plugins/marketplaces/`. It was not used to install anything.

**Decision (Phase 0):** Do **not** install external skills.

- The 12 project skills cover JARVIS-specific workflows; generic external skills would add little now.
- Installing plugins/skills can add hooks, scripts, and tool permissions; that requires explicit approval after source/license review.
- If a future need arises (e.g., document generation via official `pdf`/`docx` skills), present a recommendation with source URL, commit/version, license, purpose, and capabilities before installation. Never copy third-party skill text without verifying its license.

Provenance table for external skills:

| Source | Version/commit inspected | License as observed | Status in JARVIS |
|---|---|---|---|
| `anthropics/skills` | `c82f95bc9d46711013adb11f692bcd915f559ce0` | Repo page states Apache-2.0 for most skills; root LICENSE file not present at inspection; `skill-creator/LICENSE.txt` is Apache-2.0 | Not installed; recommended to evaluate only with approval |
| `anthropics/claude-plugins-official` (local marketplace cache) | Machine cache updated 2026-12-18 | per-plugin (not reviewed) | Not installed for JARVIS |

## 7. Hooks and automation

Configured in `.claude/settings.json`. All hooks are deterministic Python scripts using only the standard library, reading hook JSON from stdin and printing a JSON decision or exit code. No network access. They require **no special permissions** beyond the normal ability to run `python` (Python 3.14.6 is installed and on PATH in Git Bash and PowerShell); they are not granted any tool permissions.

| Hook | Event / matcher | Script | Behaviour |
|---|---|---|---|
| Destructive command guard | `PreToolUse` on `Bash\|PowerShell` | `.claude/hooks/guard_bash.py` | Heuristic deny for recognized destructive/secret commands. The quote/escape-aware scanner splits command chains and groups and normalizes path-qualified/supported prefixes (`env`, `nohup`, `time`, `nice`, `command`, `exec`, `call`) and BusyBox/Toybox applets. It inspects shell wrappers (`bash -c`/combined flags/options, `cmd /c`, PowerShell/pwsh `-Command` with case-insensitive recognized parameter abbreviations and option values, and `-Recurse:$true`/`-Recurse:$false` switch forms), `eval`/`iex`, nested/piped `xargs`, substitutions, heredocs/here-strings supplied to shell execution sinks (including `env -i`, `env -u`, path-qualified and BusyBox/Toybox shells), recursive deletes of dangerous/unresolved targets, `find -delete` (narrowing filter required before `-delete`; OR/negation/grouping before `-delete` denied), `find -exec/-execdir/-ok/-okdir` inner destructive commands, remote script piping into shells/interpreters (path-qualified/env/BusyBox targets; loopback Ollama Python data inspection allowed), Git destructive commands, DB/Docker/system patterns, and DAYMARK mutations with effective-cwd tracking across `cd` (including relative `..`/`../daymark`, `git -C`, copy/move direction, and redirects; strict read-only inspection remains allowed). Secret path-component/wildcard operands in common readers/listings/archivers/writers/deleters are denied; exact `.env.example`/`.sample`/`.template` template copies are allowed. Shell redirects, copies, moves, deletes, and write commands (`cp`/`mv`/`scp`/`rm`/`Remove-Item`/`Set-Content`/`Add-Content`/`Out-File`/`tee`/`dd`/`sed -i`) targeting protected reference artifacts or guardrail files are denied, including directory-destination copy/move targets (source basename resolved against the destination directory) and PowerShell colon-bound path parameters (`-Path:`, `-LiteralPath:`, `-FilePath:`, `-Destination:` with recognized unambiguous abbreviations and case-insensitive names). Deleting a project directory that contains protected files (for example `.claude/hooks` or `.claude`) is also denied. Unknown shell grammar is allowed (logical parser limit); recursion depth >4 denies; encoded PowerShell is not decoded; arbitrary interpreter writes are not fully prevented. |
| Protected file-write guard | `PreToolUse` on `Edit\|Write\|NotebookEdit` | `.claude/hooks/guard_file_write.py` | Denies writes: outside the JARVIS repository (session scratchpad is allowed), anywhere under the sibling `daymark` repository (explicit protection), `.git` internals, secret files (`.env`, `.env.local`, `.env.production`, other `.env.*` except `.env.example`/`.sample`/`.template`, private keys/certificates, `credentials.json`, `secrets.*`, `.npmrc`, `.netrc`, `.pypirc`, `.git-credentials`, `.aws/`, `.ssh/`, `.gnupg/`), the original reference artifacts `JARVIS_Implementation_Plan.pdf` and `JARVIS_Markdown_Documentation.zip`, and the critical guardrail files `.claude/settings.json`, `.claude/hooks/guard_bash.py`, `.claude/hooks/guard_file_write.py`, `.claude/hooks/guard_secret_read.py`, `.claude/hooks/_hook_common.py`, and `.claude/hooks/check_docs_hook.py`. Guardrail/reference-file maintenance must be done by a maintainer outside an agent session (or through an explicitly reviewed human-controlled procedure), then re-run the verification suite; agent Edit/Write is blocked. Paths are normalized/resolved for existing symlinks; symlink replacement between check and write (TOCTOU) is a documented residual limitation. |
| Secret read guard | `PreToolUse` on `Read\|Grep\|Glob` | `.claude/hooks/guard_secret_read.py` | Denies reading/listing secret files or directories via `Read`, `Grep` path/glob targeting secret patterns, or `Glob` patterns targeting secret filenames/directories, including wildcard forms such as `*.env`, `**/*.env`, `.ssh/*`, `**/.ssh/*`, `**/id_*`, `**/.aws/*`, `**/.gnupg/*`, and secret suffixes (`.pem`, `.key`, etc.). Allows exact `.env.example`/`.env.sample`/`.env.template` templates and documentation searches whose `Grep` `pattern` mentions `.env` when the path is a safe directory; secret paths/wildcards are still blocked. Broad directory `Grep` globs such as `*`/`**/*` are allowed and rely on repository ignore rules/tool behavior and human review (documented residual limitation; non-ignored secret-suffixed files such as `app.env` could be exposed). |
| Documentation link check | `PostToolUse` on `Edit\|Write\|NotebookEdit` | `.claude/hooks/check_docs_hook.py` | When the edited file is Markdown inside the repository, runs `scripts/check_docs.py` (timeout 30s). On broken relative links, exits 2 so stderr feedback is shown to Claude. Does not run tests or formatters; cheap (<1s). Does not validate heading anchors, external URLs, or backticked paths. |

Notes:

- Hooks are **heuristics**, not a security sandbox or access-control boundary. This implementation does not implement a full shell or interpreter parser. Known bypass classes include arbitrary scripts/interpreters (`python -c ...`, `node -e ...`, encoded PowerShell commands, aliases/functions, complex shell grammar not recognized by the scanner), program-performed file/network operations, and tools not covered by the configured matchers (for example MCP or browser tools). OS-level permissions, least privilege, human diff review, and application-layer controls remain the actual security boundary. See [SECURITY.md](../SECURITY.md) and `.claude/rules/security.md`.
- **Failure behavior (ADR-016):** all `PreToolUse` security guards set `onFailure: "block"`, and each hook returns exit code 1 on an internal exception, so process crashes, internal errors, missing Python, or timeouts fail closed and block the tool call with diagnostics rather than silently disabling protection. Empty, invalid JSON, missing required fields, or wrong-type hook input is denied conservatively with an explicit JSON deny decision and concise stderr diagnostic for all three security hooks. **Logical parser limits are different:** an unrecognized command form returns allow (exit 0) rather than deny; the recursion-depth limit is the exception and explicitly denies when depth exceeds 4 (`MAX_RECURSION_DEPTH`). The `PostToolUse` documentation check sets `onFailure: "continue"` because it is advisory feedback. If a guard fails to launch, fix the environment (e.g., Python/Git Bash availability) rather than bypassing the hook.
- **Known residual limitations (Phase 0.7):** encoded PowerShell commands are not decoded; arbitrary scripts/interpreters (`python -c`, `node -e`, etc.) can perform file/network operations outside recognized patterns; shell aliases/functions, variables, complex grammar, and unusual wildcard forms may not be detected; PowerShell parameter parsing covers known path parameters and recognized abbreviations but is not a full PowerShell grammar; directory-destination checks resolve source basenames against the destination directory but do not reconstruct complex glob/multiple-source filesystem behavior; `find` action/expression handling is conservative (grouped/OR/negation `-delete` and malformed action syntax are denied; unusual valid expressions may be missed); secret readers/listings not in the heuristic command set may be missed; DAYMARK tracking uses path resolution/effective cwd and unusual shell state constructs such as `cd -` may not be tracked; broad `Grep`/`Glob` directory patterns such as `*` or `**/*` are allowed and rely on ignore rules and human review (non-ignored secret-suffixed files could be exposed). `guard_bash` does not execute destructive test payloads; tests feed synthetic hook JSON only. Documented coverage is not a guarantee of complete protection.
- **Guardrail maintenance:** Because `guard_file_write.py` and `guard_bash.py` protect `.claude/settings.json`, the reference artifacts, and the hook scripts (`guard_bash.py`, `guard_file_write.py`, `guard_secret_read.py`, `_hook_common.py`, `check_docs_hook.py`), maintainers must make reviewed changes to those files by editing them directly in a controlled human session (outside an agent's write tools), review the diff, and re-run `python scripts/test_hooks.py`, `python scripts/validate_workspace.py`, and `python scripts/check_docs.py`. Agents must not bypass the write guard or weaken checks.
- They intentionally do not run test suites/formatters after edits (no expensive post-edit automation).
- Hook execution may create the git-ignored `.claude/hooks/__pycache__/` directory (Python bytecode cache). It is covered by `__pycache__/` in `.gitignore` and must never be committed; clean it before archiving or rely on Git ignore rules.
- If a legitimate command is falsely blocked, adjust the command to be explicit (e.g., avoid ambiguous compound syntax, use a specific path) or request a reviewed exception; do not work around the guard silently. Report false positives/negatives for regression-test updates.
- Hook tests: `python scripts/test_hooks.py` (cross-platform; 441 tests; Phase 0.1/0.3/0.5/0.7 regression cases cover S-01–S-07, F-01–F-11, and F-12/F-13; run on each platform before claiming platform verification).

## 8. Verification commands

```powershell
python scripts/check_docs.py          # relative Markdown links
python scripts/validate_workspace.py  # required files, frontmatter, rules, settings hooks, env placeholders
python scripts/test_hooks.py          # cross-platform hook decision tests (destructive/protected/secret/allowed cases)
```

All three are stdlib-only, offline, and safe. They run in the CI proposal (`.github/workflows/ci.yml`).

## 9. Changing the workspace

- Add/rename skills only when a distinct recurring workflow exists; keep `SKILL.md` focused (<500 lines) and verify structure.
- Add a subagent only when a narrow responsibility is not covered; keep reviewers read-only.
- Adding hooks or changing `.claude/settings.json` requires explaining the need, permissions, and failure mode first; prefer deterministic, fast, stdlib-based checks.
- Record external skill/plugin installations with provenance and approval in this document or `docs/BASELINE_REVIEW.md`.
- Re-run the three verification scripts after any workspace change.
