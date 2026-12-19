# the platform

Read-only, system-agnostic incident root cause analysis platform built for the FedEx x IITM SMART Center Hackathon.

> **Current Phase:** Phase 1 — Foundation (complete, awaiting approval for Phase 2).
> No telemetry adapters, database entities/migrations, detection algorithms, simulators, failure injector, dependency graph, investigation workflow, or confidence scoring are implemented yet.

## Architectural Principles

- **Strictly read-only toward investigated targets.** Target adapters (planned for Phases 2–3) expose only named read operations behind a fail-closed safety guard and audit log.
- **Internal DB vs. target DB separation.** The PostgreSQL container in `docker-compose.yml` is strictly for **the platform's** internal state (incidents, evidence, reports, audit records). It is never an investigated target database.
- **Deterministic core, optional LLM.** The investigation workflow must run without any LLM. Ollama and Azure OpenAI will be optional explanation providers only.
- **Evidence integrity.** All future simulator telemetry will be labelled as simulated. Phase 1 reports `database_status: "not_configured_in_phase_1"` because application DB connectivity is intentionally not implemented yet.

## Repository Layout

```text
incident-platform/
├── .env.example               # Local environment configuration template
├── .gitignore
├── .dockerignore
├── docker-compose.yml         # Internal postgres + backend + frontend baseline
├── README.md                  # Setup and verification instructions
├── PROJECT_STATUS.md          # Phase progress and current status
├── DEVELOPMENT_LOG.md         # Chronological engineering log
├── ARCHITECTURE.md            # Approved target architecture & Phase 1 state
├── HANDOVER.md                # Teammate / next-session handover notes
├── docker/
│   ├── backend.Dockerfile     # Python 3.13 slim image
│   └── frontend.Dockerfile    # Node 22 Alpine image
├── backend/
│   ├── pyproject.toml         # Phase 1 dependencies only
│   ├── app/
│   │   ├── main.py            # FastAPI app, CORS, correlation-ID middleware, GET /api/v1/health
│   │   ├── core/config.py     # Pydantic BaseSettings (secret-safe logging)
│   │   └── (empty package skeletons for Phases 2–5)
│   └── tests/test_health.py   # Phase 1 backend pytest suite
├── frontend/
│   ├── package.json           # React 19, TypeScript, Vite 6, Tailwind CSS 4, Vitest 3
│   ├── vite.config.ts         # API proxy (/api -> VITE_PROXY_TARGET or http://127.0.0.1:8000)
│   ├── tsconfig.json
│   └── src/
│       ├── App.tsx            # Minimal live /api/v1/health status shell (no mock data)
│       └── tests/App.test.tsx # Vitest tests for live status and error handling
├── simulators/                # Placeholder (.gitkeep) — Phase 3
├── failure-injector/          # Placeholder (.gitkeep) — Phase 3 (isolated from platform)
└── docs/                      # Placeholder (.gitkeep)
```

## Windows / PowerShell Prerequisites & Notes

Verified on this workspace:
- **Python:** `3.13.15` (`pip 26.2.1` system / `26.3.1` in `backend/.venv`)
- **Node.js / npm:** `v24.19.0` / `npm.cmd 11.17.0`
- **Docker Desktop:** `29.10.2` (Docker Compose `v5.8.1`), WSL 2 backend (`linux/x86_64`)

### PowerShell-specific caveats
1. **`npm.ps1` is blocked by execution policy.** Use `npm.cmd` and `npx.cmd` instead of `npm` / `npx`.
2. **Windows Application Control policy blocked `backend\.venv\Scripts\pip.exe`.** Invoke Python tooling via the interpreter module form: `.\.venv\Scripts\python.exe -m pip ...` and `.\.venv\Scripts\python.exe -m pytest`.
3. **Docker Desktop PATH:** Per-user Docker Desktop was installed under `C:\Users\gokul\AppData\Local\Programs\DockerDesktop\resources\bin`. Pre-existing terminals opened before installation need a restart or User `PATH` refresh to find `docker`.

## Running with Docker Compose

From `C:\FedEx\incident-platform`:

```powershell
# Optional: create local overrides (never commit .env)
Copy-Item .env.example .env

# Validate configuration
docker compose config

# Build and start PostgreSQL (internal), backend, and frontend
docker compose up --build -d

# Check health and ports
docker compose ps
docker compose logs --tail=20 postgres backend frontend
```

Endpoints when running:
- Frontend UI: `http://localhost:5173`
- Backend health API: `http://localhost:8000/api/v1/health`
- Proxied health API via frontend: `http://localhost:5173/api/v1/health`
- Internal PostgreSQL container: `localhost:5432` (not yet connected by backend in Phase 1)

Stop the stack:

```powershell
docker compose down
```

## Running Natively (Without Docker)

### Backend (`backend/`)

```powershell
cd C:\FedEx\incident-platform\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Frontend (`frontend/`)

```powershell
cd C:\FedEx\incident-platform\frontend
npm.cmd install
npx.cmd tsc --noEmit
npm.cmd run build
npm.cmd test
npm.cmd run dev
```

## Phase 1 Health Contract

`GET /api/v1/health` returns JSON and echoes `X-Request-ID` in the response header:

```json
{
  "status": "ok",
  "platform": "the platform",
  "phase": 1,
  "request_id": "<uuid4-or-valid-inbound-id>",
  "llm_provider": "none",
  "database_status": "not_configured_in_phase_1"
}
```

## Documentation Index

- [`PROJECT_STATUS.md`](PROJECT_STATUS.md) — Current phase status, implemented vs. planned matrix, blockers.
- [`DEVELOPMENT_LOG.md`](DEVELOPMENT_LOG.md) — Chronological log of environment checks, commands, and results.
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — Full approved 10-layer architecture and Phase 1 boundary.
- [`HANDOVER.md`](HANDOVER.md) — Continuity guide for teammates and future coding agents.
