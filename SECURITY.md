# Security Policy

## Current status

JARVIS is in Phase 0 (documentation and engineering foundation). There is no runnable application yet, and no supported release exists.

## Reporting a vulnerability

Please report suspected vulnerabilities **privately**. Do not open a public GitHub issue, discussion, or pull request that discloses the issue.

- Preferred: use GitHub private vulnerability reporting for this repository:
  <https://github.com/hariprasath-7/jarvis/security/advisories/new>
- If private reporting is unavailable, contact the repository maintainer through the GitHub account that owns this repository and ask for a private channel before sharing details.

Include, where possible:

- A description of the issue and its impact.
- Steps to reproduce or a proof of concept.
- Affected files, versions, or commits.
- Any suggested mitigation.

Do not include real user data, production credentials, or secrets in the report. Use redacted examples.

## What to expect

The maintainer will acknowledge receipt, investigate, and coordinate a fix and disclosure. Response times are best-effort for this early-stage project. Please allow a reasonable remediation window before public disclosure.

## Scope and known limitations

- There is no application code, hosted service, or supported release yet. Reports about the Phase 0 documentation, agent workspace configuration, or hooks are still welcome when they affect security of future development or contributors.
- The hooks in `.claude/hooks/` are best-effort development guardrails, **not** a security sandbox or access-control boundary. Security hooks deny malformed/incomplete hook input conservatively and check directory-destination copy/move targets and recognized PowerShell colon-bound path parameters for protected files, but encoded PowerShell, arbitrary interpreter operations, broad directory Grep globs, and tools outside configured matchers remain documented limitations (see [docs/AGENT_WORKSPACE.md](docs/AGENT_WORKSPACE.md)).
- The DAYMARK integration is not implemented. DAYMARK currently lacks authentication and per-user authorization, so no connector will be built until those exist ([docs/DAYMARK_DISCOVERY_REPORT.md](docs/DAYMARK_DISCOVERY_REPORT.md)).
- See [docs/SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md) and [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) for the security model and threat analysis.

## Supported versions

No versions are released or supported yet. This section will be updated at the first release.
