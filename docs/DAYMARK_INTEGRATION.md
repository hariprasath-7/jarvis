# DAYMARK Integration Plan

## 1. Boundary

DAYMARK owns its productivity records and business rules. JARVIS is a separate application and repository. JARVIS communicates with DAYMARK over authenticated HTTP APIs only.

**Never connect JARVIS directly to DAYMARK's PostgreSQL database.** Direct database access would couple schemas, bypass authorization/business rules, and create a serious tenant-isolation risk.

## 2. Discovery required before coding

Inspect the actual DAYMARK repository and record:
- Authentication implementation and session/token lifecycle.
- User/account model and whether multi-user ownership is enforced.
- API route list and versioning.
- Task, project, milestone, tag, and status schemas.
- Pagination, filtering, error conventions, and rate limits.
- CORS and deployment topology.
- Existing audit/event mechanisms.
- Tests proving user A cannot access user B's records.

Do not assume any of these are complete. If authentication is absent or incomplete, treat secure multi-user integration as a prerequisite, not something JARVIS can work around.

## 3. Integration authentication

Preferred approaches, in order of feasibility:
1. A documented OAuth/OIDC-style authorization flow with user-scoped access and refresh tokens.
2. A dedicated signed integration token with narrow scopes and revocation.
3. A server-to-server integration credential only when DAYMARK can securely bind each request to the correct user.

Never use one global DAYMARK credential to fetch all users' records and rely on JARVIS to filter them afterward.

## 4. Initial capability matrix

| Capability | Initial access | Later access |
|---|---|---|
| List current user's tasks | Read | Read |
| Read task details | Read | Read |
| List current user's projects | Read | Read |
| Read project milestones | Read | Read |
| Summarize project status | Derived read | Derived read |
| Create task | Not in read-only phase | Approved write |
| Update task | Not in read-only phase | Approved write |
| Complete task | Not in read-only phase | Approved write |
| Reschedule task | Not in read-only phase | Approved write, if API supports it |
| Delete records | Excluded initially | Consider only with strong confirmation |

These are desired capabilities, not claims that the endpoints currently exist.

## 5. JARVIS tool design

Potential tool names:
- `daymark_list_my_tasks`
- `daymark_get_task`
- `daymark_list_my_projects`
- `daymark_get_project`
- `daymark_list_project_milestones`
- `daymark_create_task` (later, approval-gated)
- `daymark_update_task` (later, approval-gated)
- `daymark_complete_task` (later, approval-gated)

Tool implementation must:
- Derive identity from the authenticated JARVIS session.
- Use the user's linked DAYMARK credential.
- Validate identifiers and payloads.
- Handle pagination, timeouts, rate limits, and expired credentials.
- Return normalized, minimal data.
- Log execution without logging secrets.
- Never invent a successful response when DAYMARK fails.

## 6. User experience

- User explicitly connects DAYMARK.
- Explain requested permissions.
- Show connected account and connection health.
- Allow disconnect and credential revocation.
- Display when information was last fetched.
- Show proposed writes and require approval.
- Show confirmed result or a clear failure.

## 7. Acceptance tests

- User A cannot access User B's DAYMARK tasks via JARVIS.
- Disconnecting DAYMARK prevents further calls.
- Expired credentials fail safely and offer reconnection.
- Missing endpoints are reported as unsupported, not mocked.
- DAYMARK validation errors are surfaced accurately.
- Write operations are impossible in read-only mode.
