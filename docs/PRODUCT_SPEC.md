# JARVIS Product Specification

## 1. Product definition

JARVIS is a free-first, open-source, self-hostable AI assistant that combines conversational AI with practical productivity capabilities. It should help a user understand what matters, decide what to do next, gather reliable information, and carry out permitted actions.

JARVIS is not merely a ChatGPT-style chat interface. Its differentiator is a dependable personal assistant runtime with tools, memory, scheduling, integrations, permissions, and action history.

## 2. Target users

- Individuals who want a personal AI assistant.
- Students and self-learners who need structured learning support.
- Developers who want research, coding, and workflow assistance.
- DAYMARK users who want an AI layer over their tasks and projects.
- Self-hosters and open-source contributors.

## 3. Core product principles

- Free core application; no mandatory paid plan.
- Local AI is supported as a genuine operating mode.
- Cloud AI is optional and may incur provider charges.
- Search, email, calendar, and hosting providers may impose their own limits or costs.
- No surprise charges: disclose provider, model, and known usage/cost information.
- No feature should silently switch from local to paid cloud inference.
- User data is private by default and isolated by account.
- The assistant must distinguish facts, assumptions, suggestions, and completed actions.
- Never claim an action succeeded until the relevant tool/API confirms success.

## 4. Main capabilities

### 4.1 Assistant chat
- Persistent conversations and conversation history.
- Streaming responses.
- Conversation rename, archive, delete, and export.
- Context-aware follow-up within a conversation.
- Provider/model selection and visible provider status.
- Clear errors when a provider is offline or unavailable.

### 4.2 Daily and weekly planning
- Read goals, tasks, deadlines, milestones, estimated effort, and availability from connected sources.
- Suggest priorities and a realistic schedule with breaks and buffers.
- Explain why items were prioritized.
- Let the user review and edit a plan.
- Reschedule based on completion, delays, and changed availability.
- Never invent task details or claim a plan was saved unless persistence succeeds.

### 4.3 Research assistant
- Search the web through a replaceable search-provider interface.
- Retrieve and summarize relevant sources.
- Display source title, URL, publisher/domain, and date when available.
- Distinguish sourced claims from model-generated interpretation.
- Identify conflicting or stale information.
- Save research notes and optionally create follow-up tasks.
- Respect provider terms, rate limits, and robots/access restrictions.

### 4.4 Memory
- Conversation context: short-lived context needed to answer the current conversation.
- User memory: explicitly reviewable preferences, goals, and durable facts.
- Project memory: context scoped to a project or connected workspace.
- Research memory: saved notes and source references.
- User controls to inspect, edit, export, disable, and delete memory.
- Memory retrieval must be scoped to the authenticated user and relevant workspace.

### 4.5 Reminders and notifications
- One-time and recurring reminders.
- Due-date and overdue reminders.
- Snooze, dismiss, complete, and quiet hours.
- Time-zone-aware scheduling.
- In-app notifications first; browser/desktop push and email are optional channels.
- Persistent backend jobs, retries, idempotency, and delivery status.
- Explain the runtime limitation: self-hosted reminders require the host to be running.

### 4.6 Focus and work sessions
- Focus timer and configurable work/break intervals.
- Link a session to a task or goal.
- Session notes and completion summary.
- User-controlled tracking; no invasive monitoring.

### 4.7 Learning coach
- Learning paths and daily missions.
- Explanations, practice questions, quizzes, and revision prompts.
- Track user-approved progress and weak areas.
- Optional integration with DAYMARK learning structures.
- Do not duplicate another platform's learning records without an explicit sync design.

### 4.8 Project intelligence
- Summarize project status from connected, authorized data.
- Identify blocked, overdue, or dependency-constrained work.
- Suggest next actions and surface workload conflicts.
- Show the source data and last refresh time.
- Treat estimates and predictions as estimates, not facts.

### 4.9 Workflow automation
- Trigger / condition / action workflows.
- Examples: morning briefing, weekly review, overdue-task digest.
- Run history, failure visibility, retries, and pause controls.
- Approval gates for writes and external side effects.
- Start with a small set of built-in workflows before creating a general visual automation builder.

### 4.10 Writing and developer assistance
- Draft emails, notes, reports, project updates, and task descriptions.
- Optional GitHub and development-tool integrations.
- Terminal, file-system, and computer actions are high-risk capabilities and must be separately permissioned, sandboxed where possible, and approval-gated.

## 5. Operating modes

| Mode | Behaviour |
|---|---|
| Chat | Answer and discuss; no external writes |
| Plan | Read permitted context and propose a plan; do not apply changes |
| Assist | Execute explicitly approved actions |
| Automation | Run narrowly configured workflows within granted permissions |

The UI must make the active mode visible. Do not introduce unrestricted autonomous operation in the MVP.

## 6. DAYMARK relationship

DAYMARK remains the source of truth for its own tasks, projects, milestones, and other records. JARVIS accesses DAYMARK through authenticated, documented APIs only. It must not connect directly to DAYMARK's database or bypass business logic.

A DAYMARK user should receive a separate, isolated JARVIS workspace associated with that user's authenticated identity. Do not assume current DAYMARK authentication or multi-tenancy is complete: inspect the actual codebase and document gaps before implementation.

JARVIS must remain useful when DAYMARK is disconnected or not installed.

## 7. Free-first operating model

- JARVIS application: free and open source.
- Local inference: no model API bill, but uses the user's hardware and electricity.
- BYO cloud key: optional; provider billing belongs to the user.
- Web search and external integrations: use free tiers where available, but disclose quotas and provider terms.
- Hosted deployment: infrastructure has real costs. A future hosted service may need funding or sponsorship, but it must not be confused with the free self-hosted project.
- No paid-only core feature gate in the initial product plan.

## 8. MVP scope

### Include
- Local installation and configuration.
- Ollama provider adapter.
- At least one optional cloud-provider adapter behind the same interface.
- Persistent chat and streaming.
- Provider health/status and clear error handling.
- Basic tool registry with read-only example tool.
- Action/event logging foundation.
- Export/delete controls for local data.
- Automated tests and setup docs.

### Exclude from MVP
- Full DAYMARK write integration.
- Unrestricted desktop/computer control.
- Multi-agent orchestration.
- Complex workflow builder.
- Voice calling.
- Calendar/email integrations.
- Public multi-tenant hosted SaaS.
- Automatic background actions with broad permissions.

## 9. Success criteria

- A new contributor can install JARVIS using documented steps.
- A user can chat using a local model without entering a paid API key.
- A provider outage produces a clear, recoverable error.
- Conversations persist across restarts.
- No user can access another user's records in any multi-user deployment.
- Tool calls are validated and logged.
- The app never reports a write as successful without confirmation.
- Core tests run in CI on supported platforms.
