# JARVIS — Technology Stack and Compatibility Review

**Status:** Phase 0 research record. Versions were inspected on 2026-12-18 from official registries (PyPI, npm), GitHub releases, and the local environment. **No application packages were installed.** Exact pins are locked in Phase 1 when the backend/frontend are created; this document records the proposal, alternatives, trade-offs, and confidence.

Baseline direction: [ARCHITECTURE.md](ARCHITECTURE.md) §2 and the Phase 0 brief. Do not add dependencies merely because they are current or trending.

## 1. Recommended stack (initial proposal)

| Layer | Choice | Verified current version | Local environment | Recommendation / notes |
|---|---|---|---|---|
| Frontend framework | React + TypeScript | React 19.3.1 | Node 24.18.0 | Recommended/baseline direction (initial proposal; no stack ADR yet); use React 19 with strict TypeScript |
| Build tool | Vite | 8.4.4 | npm 11.16.0 | Requires Node `^20.19.0 \|\| >=22.12.0`; Node 24 compatible |
| React plugin | `@vitejs/plugin-react` | 6.3.1 | — | Peer requires Vite `^8.0.0` |
| Styling | Tailwind CSS (+ `@tailwindcss/vite`) | 4.3.5 | — | v4 Vite plugin; no PostCSS config required |
| TypeScript | TypeScript | 7.1.2 latest; **6.0.3 recommended** | — | **Compatibility finding:** `typescript-eslint` 8.76.0 peers require `typescript >=4.8.4 <6.1.0`, so TS 7.1.2 is not usable with it today. Pin 6.0.3 for Phase 1 unless lint tooling changes are evaluated. |
| Linting | ESLint + typescript-eslint | ESLint 10.17.0, typescript-eslint 8.76.0 | — | eslint-plugin-react-hooks 7.1.1 supports ESLint 10. Adopt in Phase 1 |
| Frontend tests | Vitest (+ Testing Library, jsdom) | Vitest 5.1.2, @testing-library/react 16.3.3, jsdom 31.3.0 | — | Vitest 5 engines require Node `^22.12.0 \|\| ^24.0.0 \|\| >=26.0.0`; Node 24 compatible |
| Backend | Python + FastAPI | FastAPI 0.168.3 | Python 3.14.6 | `requires_python >=3.11`; pure-Python wheel; compatible direction |
| ASGI server | Uvicorn | 0.58.0 | — | `requires_python >=3.11`; add `[standard]` extras in Phase 1 |
| Validation / settings | Pydantic + pydantic-settings | Pydantic 2.14.4, pydantic-settings 2.16.4 | — | v2 models; typed env settings with `JARVIS_` prefix proposal |
| ORM | SQLAlchemy | 2.1.10 | — | `requires_python >=3.11`; cp314 win_amd64 wheels available on PyPI |
| Migrations | Alembic | 1.20.1 | — | Pure-Python; works with SQLAlchemy 2.1 (verify via `uv lock` in Phase 1) |
| Local database | SQLite | stdlib via SQLAlchemy | Python 3.14 | Zero service overhead; no Docker required |
| Multi-user database | PostgreSQL | 16 (DAYMARK uses 16-alpine) | Docker 29.7.2; DAYMARK Postgres on host port 5433 | Use a distinct JARVIS database/port (e.g., 5434) to avoid collision; not needed for initial local workflow |
| Streaming | Server-Sent Events | `sse-starlette` 4.0.1 (candidate) or FastAPI `StreamingResponse` | — | Evaluate `sse-starlette` vs raw StreamingResponse in Phase 1; `requires_python >=3.11` |
| HTTP client | httpx | 0.29.0 (candidate) | — | Also used by FastAPI TestClient; async client for Ollama/integrations |
| Backend tests | Pytest (+ httpx) | pytest 9.2.0, httpx 0.29.0 | — | Pure-Python wheels; add pytest-asyncio/pytest-anyio only if needed and evaluated |
| Backend lint/format | Ruff | 0.17.8 | — | Binary wheel `py3-none-win_amd64` exists (checked PyPI file list); fast, replaces black/flake8/isort |
| Python env manager | uv | 0.14.0 latest; **0.5.9 installed** | uv 0.5.9 | Installed CLI works but is old (Dec 2024). Consider `uv self update` before Phase 1; not required for Phase 0 |
| Local model runtime | Ollama | Server/client 0.40.14 | Reachable at `127.0.0.1:11434`; models `qwen2.5-coder:3b` (tools capable) and `qwen2.5:1.5b` | Use existing models; do not hardcode model name in code; configurable via env |
| Desktop shell | Tauri | Not evaluated for Phase 0 | — | Planned Phase 9 only |
| Packaging / containers | Documented scripts; Docker optional | Docker 29.7.2 installed | — | Do not require Docker for local development |

## 2. Compatibility findings (verified)

### Python 3.14.6

- All inspected backend packages declare `requires_python <= 3.14` compatibility (`>=3.10` or `>=3.11`).
- SQLAlchemy 2.1.10 publishes cp314 Windows wheels; FastAPI, Alembic, Pydantic, pydantic-settings, Uvicorn, sse-starlette, httpx, pytest, and psycopg publish pure-Python wheels. Ruff 0.17.8 publishes a Windows binary wheel.
- **Caveat:** metadata/wheel checks are not an install or test run. `uv lock` and the Phase 1 test suite must confirm the actual resolution; if a transitive dependency lacks 3.14 support, prefer the latest supported stable Python for the project rather than forcing unsupported combos. Proposed `requires-python >=3.12` with development on 3.14.6 (ADR-013, pending confirmation).
- Installed `uv` 0.5.9 is older than latest 0.14.0; it may lack newer features. Recommend updating (`uv self update`) before Phase 1, with user approval. Not required for Phase 0.

### Node 24.18.0 / npm 11.16.0

- Vite 8.4.4 engines: `^20.19.0 || >=22.12.0` → Node 24 supported.
- Vitest 5.1.2 engines: `^22.12.0 || ^24.0.0 || >=26.0.0` → Node 24 supported.
- `@vitejs/plugin-react` 6.3.1 peers require Vite `^8.0.0` → pair with Vite 8.
- **TypeScript 7.1.2 conflict:** latest `typescript-eslint` 8.76.0 declares peer TypeScript `>=4.8.4 <6.1.0`. Recommend TypeScript **6.0.3** for Phase 1 (latest 6.0.x on npm) so linting/type-aware rules work; revisit TS 7 when typescript-eslint supports it. Verify with `npm install` and `npm run lint` in Phase 1.
- Tailwind CSS 4.3.5 pairs with `@tailwindcss/vite` 4.3.5; confirm Vite 8 compatibility at install time.

### Hardware / resource fit

- Windows 10 (10.0.19045), Intel i5-11400H (12 logical CPUs), **8 GB RAM** (only ~0.5 GB free at inspection due to running services), NVIDIA GTX 1650 Max-Q **4 GB VRAM** (~3.9 GB free), Intel UHD integrated GPU, driver 610.78.
- Installed local models are appropriate for 4 GB VRAM: `qwen2.5-coder:3b` Q4_K_M (~1.93 GB file, tools capability) and `qwen2.5:1.5b` Q4_K_M (~0.99 GB file). Avoid larger models or multi-model concurrency by default; keep no heavy background services in the initial local workflow.
- PostgreSQL runs in Docker for DAYMARK on host port 5433; port 8000 is occupied by DAYMARK's API. JARVIS must not assume these ports are free (proposed API port 8001, ADR-012; separate Postgres port/database if used later).

### Runtime services observed

| Service | Observation |
|---|---|
| Ollama | `GET http://127.0.0.1:11434/api/version` → `0.40.14`; `/api/tags` lists two models. Generation/inference was **not** exercised during Phase 0. |
| DAYMARK API | `GET http://127.0.0.1:8000/health` → `{"status":"healthy"}` (port 8000 occupied). |
| PostgreSQL (DAYMARK) | Listening on `127.0.0.1:5433`; do not touch. |

## 3. Alternatives and trade-offs for major choices

| Decision | Chosen direction | Alternatives considered | Why / trade-off | Confidence |
|---|---|---|---|---|
| Backend architecture | Modular monolith (ADR-004) | Microservices; third-party agent framework | Lower ops complexity for open-source self-hosting; clear boundaries allow later extraction; own runtime gives control over permissions/traces (ADR-005). Framework re-evaluation when complexity grows. | High |
| Database path | SQLite local; PostgreSQL production (ADR-006) | PostgreSQL-only; SQLite-only | SQLite removes setup for local users; PostgreSQL supplies production concurrency. Trade-off: maintain portable SQL/migrations and validate before multi-user production. | High |
| API/streaming | REST + SSE | WebSocket; GraphQL; tRPC | Simple request/streaming model, works through proxies, easy to test; WebSocket adds bidirectional complexity not needed for MVP. | Medium–High |
| Local inference | Ollama adapter via provider interface | Direct llama.cpp bindings; other local runtimes | Matches user environment and existing models; adapter hides specifics. Trade-off: depends on Ollama API evolution. | High |
| Cloud inference | Optional adapter behind same interface; provider TBD | No cloud support; multiple cloud adapters in MVP | Baseline MVP requires at least one optional cloud adapter; choosing the first provider is an open decision. Do not implement before explicit selection. | Medium |
| Desktop shell | Tauri in Phase 9 | Electron; PWA only | Lower footprint than Electron, reuses web UI; deferred until web experience stabilizes. | Medium |
| Styling / UI | Tailwind CSS v4 + accessible primitives | CSS modules; component library lock-in | Utility-first with design tokens; avoid adopting a heavy component framework before UI needs. | Medium |
| Test tooling | Pytest + Vitest | unittest; Jest | Baseline direction; Vitest aligns with Vite. | High |
| Agent runtime | Own bounded loop + tool registry (ADR-005) | LangChain/LlamaIndex-style orchestration now | Full control of permissions, approvals, limits, traces; fewer dependencies. Re-evaluate if orchestration complexity grows. | Medium–High |
| Search provider | Replaceable interface; provider TBD | Single hardcoded provider | Baseline requires replaceability, terms/rate-limit respect; first provider is an open decision (free-tier terms must be reviewed). | High (interface), Low (provider choice) |
| Vector memory | Defer embeddings/vector DB | Add vector store in MVP | Baseline: begin relational search; add vectors after real need + evaluation set. Avoid embedding/DB dependency weight. | High |

## 4. Dependency policy

- Pin application dependencies in lockfiles (`uv.lock`, `package-lock.json`) when Phase 1 begins; keep lower/upper version bounds consistent with supported majors.
- Verify compatibility before adopting; prefer stable APIs, maintained upstreams, and security advisories review.
- Do not install application dependencies as part of Phase 0. `.env.example` and docs only.
- Re-check versions and advisories at the start of each implementation phase; record major stack changes as ADRs.

## 5. Verification performed for this review

| Check | Method | Result |
|---|---|---|
| Local tool versions | `python --version`, `node --version`, `npm --version`, `uv --version`, `git --version`, `docker --version`, `ollama --version`/HTTP API | Recorded in [ENVIRONMENT_REPORT.md](ENVIRONMENT_REPORT.md) |
| Python package versions / `requires_python` | PyPI JSON API for FastAPI, SQLAlchemy, Alembic, Pydantic, pydantic-settings, Uvicorn, sse-starlette, httpx, pytest, ruff, psycopg, uv | See table above |
| cp314 Windows wheels | PyPI release file lists | SQLAlchemy cp314 win_amd64; pure-Python wheels for others; ruff win_amd64 binary wheel |
| npm versions / engines / peers | `npm view` for Vite, React, Tailwind, TypeScript, Vitest, plugin-react, typescript-eslint, ESLint, react-hooks plugin, Testing Library, jsdom, @tailwindcss/vite | See tables above; TS 7 / typescript-eslint mismatch identified |
| GitHub Actions versions | GitHub releases API | actions/checkout v7.0.1, actions/setup-python v7.1.0, astral-sh/setup-uv v10.4.2 |
| Ollama models | `GET /api/tags` | Two models listed; inference not run |

**Not verified (requires Phase 1 or explicit approval):** actual `uv sync`/`uv lock`, `npm install`, backend/frontend build, tests, TypeScript/ESLint run, Ollama generation, PostgreSQL setup for JARVIS, Tauri, first cloud provider, first search provider.
