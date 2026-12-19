# Proposed Repository Structure

Keep JARVIS in its own repository, separate from `D:\daymark`. The tree below is a target shape, not a requirement to create every directory immediately. Add modules when a phase needs them.

```text
jarvis/
├── README.md
├── LICENSE
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── SECURITY.md
├── CHANGELOG.md
├── .gitignore
├── .env.example
├── pyproject.toml
├── uv.lock
├── package.json                 # optional workspace root
├── docs/
│   ├── PRODUCT_SPEC.md
│   ├── ARCHITECTURE.md
│   ├── REPOSITORY_STRUCTURE.md
│   ├── IMPLEMENTATION_ROADMAP.md
│   ├── SECURITY_AND_PRIVACY.md
│   ├── DAYMARK_INTEGRATION.md
│   ├── DEVELOPMENT_WORKFLOW.md
│   └── DECISIONS.md
├── backend/
│   ├── pyproject.toml           # if backend is independently packaged
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   └── v1/
│   │   ├── core/                # config, logging, lifecycle
│   │   ├── db/                  # session, base, migrations
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── agent/
│   │   │   ├── runtime/
│   │   │   ├── planning/
│   │   │   ├── policies/
│   │   │   └── traces/
│   │   ├── providers/
│   │   │   ├── base.py
│   │   │   └── ollama/
│   │   ├── tools/
│   │   │   ├── registry.py
│   │   │   └── builtins/
│   │   ├── memory/
│   │   ├── research/
│   │   ├── scheduler/
│   │   └── integrations/
│   │       └── daymark/
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── security/
├── frontend/
│   ├── package.json
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── chat/
│   │   │   ├── providers/
│   │   │   └── activity/
│   │   ├── lib/
│   │   └── styles/
│   └── tests/
├── desktop/                     # future Tauri shell
├── scripts/
├── .github/
│   ├── workflows/
│   └── ISSUE_TEMPLATE/
└── e2e/
```

## Structure rules

- Do not create empty placeholder packages for every future feature.
- Keep provider-specific code inside its adapter.
- Keep DAYMARK-specific code inside `integrations/daymark`.
- Keep business logic in services, not route handlers.
- Keep API schemas separate from database models.
- Do not store secrets in source control or test fixtures.
- Prefer dependency injection for providers, database sessions, and integrations.
- Tests should mirror the code boundary they verify.
- Add `desktop/` only when the web experience is stable enough to package.
