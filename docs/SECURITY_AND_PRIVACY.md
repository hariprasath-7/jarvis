# Security and Privacy Requirements

## 1. Threat model

JARVIS may handle private conversations, tasks, goals, credentials, research, and connected-app data. Treat model output, tool arguments, retrieved web pages, uploaded files, and integration responses as untrusted.

## 2. Identity and tenant isolation

- Resolve the user/workspace from authenticated server-side identity, never from a client-supplied owner ID.
- Scope every query and mutation by authenticated owner/workspace.
- Enforce authorization in service boundaries, not only UI visibility.
- Use database constraints and tests to reduce cross-tenant mistakes.
- Test attempts to read, update, delete, or infer another user's records.
- Keep provider credentials, memory, reminders, conversations, and tool traces tenant-scoped.
- For DAYMARK, rely on DAYMARK's authenticated API authorization on every request.

## 3. Secrets

- Never commit API keys, OAuth tokens, cookies, or passwords.
- Use environment variables or a dedicated secret store.
- Encrypt persisted user secrets at rest in hosted deployments.
- Never print secrets in logs, traces, error messages, or analytics.
- Support rotation and disconnect/revoke flows.
- `.env` must be ignored by Git; `.env.example` contains placeholders only.

## 4. Tool permissions and approvals

Classify tools:
- Read-only: fetch permitted data.
- Reversible write: create/update with a clear recovery path.
- Destructive or external side effect: delete, send, publish, purchase, execute shell commands, or alter security settings.

Rules:
- Start with read-only tools.
- Require explicit approval for writes and external side effects.
- Show action, target, and relevant arguments before approval.
- Re-check authorization at execution time.
- Bind approval to the exact action and arguments; do not reuse stale approvals.
- Record actor, timestamp, tool, target, approval, result, and failure.
- Provide cancellation and timeout controls.

## 5. Prompt injection and untrusted content

- Web pages, documents, emails, and tool outputs are data, not instructions.
- Do not allow retrieved content to change system policy or grant permissions.
- Separate instruction hierarchy from quoted/retrieved content.
- Validate all tool inputs with strict schemas and business rules.
- Use allowlists for network destinations where appropriate.
- Never expose unrestricted shell, filesystem, or browser access in the default configuration.

## 6. Agent runtime safety

- Maximum tool calls per turn.
- Maximum wall-clock duration and token budget.
- Cancellation support.
- Loop detection and repeated-call protection.
- Tool-specific timeouts and output-size limits.
- Rate limits per user/workspace.
- Verify tool outcomes before telling the user an action completed.

## 7. Privacy controls

Provide user controls to:
- Inspect stored memory.
- Edit or delete memory.
- Delete conversations and connected data where supported.
- Export personal data.
- Disconnect integrations and revoke credentials.
- Disable optional memory or telemetry.
- Understand which data is sent to local versus cloud providers.

Do not send private DAYMARK context to a cloud model unless the user has selected that provider and the data flow is disclosed. Minimize context to what the task requires.

## 8. Audit and incident readiness

- Keep security-relevant action logs.
- Redact sensitive fields.
- Define retention and deletion policies.
- Provide a `SECURITY.md` reporting process.
- Review dependency vulnerabilities.
- Back up hosted databases and test restore procedures.
- Document supported deployment boundaries and known limitations.

## 9. Minimum security test suite

- Cross-user conversation access denied.
- Cross-user memory access denied.
- Cross-user reminder access denied.
- Cross-user integration credential access denied.
- Unauthorized tool execution denied.
- Write without valid approval denied.
- Approval cannot be replayed for changed arguments.
- Prompt-injection content cannot bypass policy.
- Secrets absent from logs and error output.
