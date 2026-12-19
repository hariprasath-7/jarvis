# JARVIS — Phase 0 Environment Report

**Inspected:** 2026-12-18 on the development machine (`D:\jarvis`). Read-only inspection of `D:\daymark` was also performed for integration discovery; DAYMARK was not modified.

**Snapshot notice:** All hardware, toolchain, service, and port observations below are a point-in-time snapshot captured during the 2026-12-18 inspection (unless noted otherwise). Running services and free memory can change; re-verify before relying on them in a later phase.

## 1. Hardware and OS

| Item | Observed value |
|---|---|
| OS | Windows 10 Home Single Language 10.0.19045 |
| CPU | 11th Gen Intel(R) Core(TM) i5-11400H @ 2.70GHz, 12 logical processors |
| RAM | 8 GB total (`TotalVisibleMemorySize`: 8,083,108 KB ≈ 7.7 GiB); ~536,368 KB (~524 MB) free at inspection due to running services |
| Discrete GPU | NVIDIA GeForce GTX 1650 with Max-Q Design, 4096 MiB VRAM (~3938 MiB free), driver 610.78 |
| Integrated GPU | Intel(R) UHD Graphics |
| Shell | Git Bash available for hook/test commands; primary developer environment Windows/PowerShell |

**Implication:** Keep the initial local workflow lightweight. Do not require Docker for local development. Use small local models; avoid adding heavy background services or multiple concurrent model loads.

## 2. Toolchain versions (verified)

| Tool | Version | Notes |
|---|---|---|
| Python | 3.14.6 (`C:\Python314\python.exe`, 64-bit, build Jun 10 2026) | Resolves as `python` in Git Bash and PowerShell |
| Node.js | v24.18.0 | Compatible with Vite 8 and Vitest 5 engine ranges |
| npm | 11.16.0 | — |
| uv | 0.5.9 (0652000cb, 2024-12-13) | Older than latest 0.14.0; consider `uv self update` before Phase 1 |
| Git | 2.54.0.windows.1 | Repository `D:\jarvis`, branch `main`, **no commits yet (as of 2026-12-18)**; remote `origin` = `https://github.com/hariprasath-7/jarvis.git` |
| Docker | 29.7.2 | Installed but not required for JARVIS local development |
| Ollama server | 0.40.14 (`GET http://127.0.0.1:11434/api/version`) | Reachable on localhost |
| Ollama client | 0.40.14 | CLI present; an `ollama list` invocation did not return promptly in the inspection shell. Direct HTTP API verification succeeded; prefer the HTTP API for checks. |

### Ollama models observed (`GET /api/tags`)

| Model | Size (file) | Quantization | Capabilities |
|---|---|---|---|
| `qwen2.5-coder:3b` | ~1.93 GB (`1929912626` bytes) | Q4_K_M | completion, tools, insert; context length 32768 |
| `qwen2.5:1.5b` | ~0.99 GB (`986061892` bytes) | Q4_K_M | completion, tools; context length 32768 |

- Model generation/inference was **not** exercised in Phase 0; verify response streaming and tool-call support in Phase 1.
- Do not hardcode a model name in code; configure it (`.env.example` has an empty `JARVIS_OLLAMA_MODEL` placeholder).

## 3. Running services and ports observed (snapshot 2026-12-18)

| Port | Process / observation | Implication for JARVIS |
|---|---|---|
| `127.0.0.1:8000` | DAYMARK API; `GET /health` → `{"status":"healthy"}` | Do **not** default JARVIS API to 8000; ADR-012 proposes 8001 |
| `127.0.0.1:5433` | PostgreSQL (DAYMARK Docker Compose) | Do not touch; if JARVIS uses PostgreSQL later, choose a separate port/database |
| `127.0.0.1:11434` | Ollama | Use via configured base URL |
| `5173` | No listener observed during the initial 2026-12-18 inspection; a later Phase 0.1 audit observed `[::1]:5173` listening | Treat as a volatile dev-server port; re-verify at Phase 1 |

`D:\daymark` is a separate Git repository (do not modify). Its `.env` was not read (secrets). Only `.env.example` was inspected with placeholder secrets redacted.

## 4. Repository state before Phase 0 work

- `D:\jarvis` initialized Git repo on `main`, zero commits, remote `origin` configured.
- Untracked inputs: `JARVIS_Implementation_Plan.pdf`, `JARVIS_Markdown_Documentation.zip`, `docs/` (9 original Markdown files).
- The 9 files in `docs/` matched the supplied zip contents byte-for-byte; `docs/README.md` corresponds to the zip's `JARVIS_Project_Plan/README.md` (the root README was not yet placed in the repository root, so a root `README.md` was created in this pass).

## 5. Ecosystem compatibility findings (summary)

Detailed sources and tables are in [TECH_STACK.md](TECH_STACK.md).

- **Python 3.14.6:** FastAPI 0.168.3, SQLAlchemy 2.1.10, Alembic 1.20.1, Pydantic 2.14.4, pydantic-settings 2.16.4, Uvicorn 0.58.0, sse-starlette 4.0.1, httpx 0.29.0, pytest 9.2.0, Ruff 0.17.8 all accept Python 3.14 per `requires_python`; SQLAlchemy has cp314 win_amd64 wheels; most others are pure-Python wheels; Ruff has a Windows binary wheel. Actual install/lock not run.
- **Node 24.18.0:** Vite 8.4.4 and Vitest 5.1.2 support Node 24; `@vitejs/plugin-react` 6.3.1 pairs with Vite 8.
- **TypeScript:** latest is 7.1.2, but `typescript-eslint` 8.76.0 peers require TypeScript `<6.1.0`. Recommend TypeScript **6.0.3** for Phase 1 until tooling supports TS 7.
- **Frontend misc:** React 19.3.1, Tailwind CSS 4.3.5 (+ `@tailwindcss/vite` 4.3.5), ESLint 10.17.0, eslint-plugin-react-hooks 7.1.1, @testing-library/react 16.3.3, jsdom 31.3.0.
- **GitHub Actions (for CI proposal):** actions/checkout v7.0.1, actions/setup-python v7.1.0, astral-sh/setup-uv v10.4.2 (release dates 2026-07, 2026-10, 2026-12 respectively).

## 6. DAYMARK visibility (summary)

The DAYMARK repository at `D:\daymark` (HEAD `798f7c6`) has FastAPI backend, PostgreSQL 16 via Docker, Alembic, tasks/tags/projects/milestones APIs at `/api/v1`, but **no authentication, no user/ownership model, and no tenant isolation**. Full findings and integration prerequisites are in [DAYMARK_DISCOVERY_REPORT.md](DAYMARK_DISCOVERY_REPORT.md). This confirms that Phase 3 integration cannot start until DAYMARK-side prerequisites exist.

## 7. Unknowns / not verified

- Actual Ollama generation, tool-calling, streaming latency, and VRAM usage for the two installed models.
- `uv lock`/`uv sync` resolution under Python 3.14.6, and frontend `npm install`/build/test under Node 24.18.0.
- GitHub repository state (whether remote is empty/private), and CI workflow execution on GitHub.
- Tauri toolchain prerequisites, PostgreSQL for JARVIS, and search/cloud provider access (not evaluated).
- Supported OS matrix beyond this Windows 10 machine.

## 8. Reproduction commands

```text
python --version
node --version
npm --version
uv --version
git --version
docker --version
git -C D:\jarvis status --short
git -C D:\jarvis remote -v
curl http://127.0.0.1:11434/api/version
curl http://127.0.0.1:11434/api/tags
curl http://127.0.0.1:8000/health
nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv,noheader
netstat -ano | findstr ":8000 :5173 :11434 :5433"
```
