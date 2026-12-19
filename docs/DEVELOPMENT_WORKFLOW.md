# Development Workflow

## 1. Development principles

- Work in small, verifiable increments.
- Keep JARVIS and DAYMARK in separate Git repositories.
- Do not combine unrelated features in one change.
- Read the existing code before modifying it.
- Prefer complete vertical slices over broad scaffolding.
- Never claim tests passed unless they were run and their results observed.
- Update documentation when behaviour or setup changes.

## 2. Local development baseline

Recommended workflow (exact commands will be finalized after Phase 0 version checks):

```powershell
# Backend
cd backend
uv sync
uv run uvicorn app.main:app --reload

# Frontend
cd ..\frontend
npm install
npm run dev
```

Ollama should be running separately. Configure its base URL and selected model through environment/configuration; do not hardcode a machine-specific path or model name.

## 3. Configuration

- Commit `.env.example`, never `.env`.
- Validate configuration at startup.
- Provide safe defaults for local development.
- Do not silently enable cloud inference.
- Clearly identify the active provider and model.
- Keep secrets out of frontend bundles.

## 4. Quality gates

Backend:
- Formatting and linting.
- Type checking where configured.
- Unit tests.
- API/integration tests.
- Security and tenant-isolation tests.

Frontend:
- Linting and type checking.
- Component and feature tests.
- Accessibility checks for critical flows.
- Build verification.

Repository:
- CI on pull requests.
- Dependency review.
- Migration checks.
- No secrets committed.
- Documentation and changelog updated where appropriate.

## 5. Git workflow

- `main` stays releasable.
- Use short feature branches.
- Use focused commits with descriptive messages.
- Review diffs before committing.
- Do not rewrite shared history without agreement.
- Tag releases using Semantic Versioning once release discipline is established.

## 6. Agent-assisted coding instructions

When using a coding agent:
- Give it one bounded task at a time.
- Ask it to inspect relevant code before editing.
- State files or boundaries it must not change.
- Require tests and actual command output.
- Require a final report listing changes, rationale, files created/modified/deleted, verification commands/results, diff/stat, Git status, and unfinished work.
- Review the diff yourself before accepting the task.

## 7. Release readiness

- Clean install tested from docs.
- Database migration and upgrade path verified.
- Configuration documented.
- Known limitations listed.
- Security review completed for exposed tools and integrations.
- Backup/export/delete behaviour tested.
- License and third-party notices reviewed.
