# Handover Guide

This document enables another teammate or AI coding agent to continue development from Phase 1 without access to the prior conversation.

## 1. Current State (Read This First)

- **Location:** `C:\FedEx\incident-platform\` (never place project files directly in `C:\FedEx\`).
- **Git:** Branch `main`, remote `origin: https://github.com/gokul-x007/FedEx.git`, **no commits yet**. All Phase 1 files are currently untracked.
- **Completed phase:** **Phase 1 — Foundation** only.
- **Phase gate:** **STOPPED awaiting explicit user approval before starting Phase 2.** Do not start Phase 2 without explicit confirmation from the user.
- **Product naming rule:** Always refer to the product as `"the platform"`. Do not invent a brand/agent name.

## 2. Running Stack Right Now

At the end of Phase 1 verification, the Docker Compose stack was left **up and healthy**:

- `platform-postgres` (`postgres:16-alpine`, PostgreSQL `16.16`) — `localhost:5432` (**internal platform DB only; not yet connected by backend**)
- `platform-backend` (FastAPI `0.168.3`, Python `3.13`) — `http://localhost:8000/api/v1/health`
- `platform-frontend` (React `19`, Vite `6.4.6`, Tailwind CSS `4`) — `http://localhost:5173` (proxies `/api` → `http://backend:8000`)

Check status at any time (if `docker` is not on your shell's PATH, prepend `C:\Users\gokul\AppData\Local\Programs\DockerDesktop\resources\bin`):

```powershell
cd C:\FedEx\incident-platform
docker compose ps
```

## 3. Environment Gotchas on This Machine

1. **Docker Desktop PATH:** Installed per-user at `C:\Users\gokul\AppData\Local\Programs\DockerDesktop\resources\bin` (User PATH only). Open a new terminal or prepend it to `$env:Path`.
2. **Windows Application Control blocks `backend\.venv\Scripts\pip.exe`:** Always run backend tools via the interpreter:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install ...
   .\.venv\Scripts\python.exe -m pytest
   ```
3. **PowerShell blocks `npm.ps1`:** Always use `npm.cmd` and `npx.cmd`.
4. **Optional LLM:** Ollama is not installed on this host. Keep `LLM_PROVIDER=none` as the default.
5. **Dev dependency advisories:** `npm.cmd install` reported 3 vulnerabilities (1 moderate, 2 critical) in npm packages. Inspect with `npm.cmd audit` before changing versions.
6. **Starlette warning:** `test_health.py` emits 1 `StarletteDeprecationWarning` about `httpx` vs `httpx2` in `starlette.testclient`.

## 4. Exact Verification Commands

Backend (`C:\FedEx\incident-platform\backend`):
```powershell
.\.venv\Scripts\python.exe -m pytest
```
Expected result (verified): `6 passed, 1 warning`.

Frontend (`C:\FedEx\incident-platform\frontend`):
```powershell
npx.cmd tsc --noEmit
npm.cmd run build
npm.cmd test
```
Expected result (verified): exit 0, `2 passed`.

Docker (`C:\FedEx\incident-platform`):
```powershell
docker compose config
docker compose ps
Invoke-WebRequest http://localhost:8000/api/v1/health -UseBasicParsing
Invoke-WebRequest http://localhost:5173/api/v1/health -UseBasicParsing
```

## 5. Planned Next Step: Phase 2 — Contracts & Database (Wait for Approval)

When the user explicitly approves Phase 2, implement:

1. Universal Pydantic telemetry event models (`metric`, `log`, `trace`, `change`, `heartbeat`) with strict validation, provenance, timezone-aware timestamps, and secret exclusion.
2. SQLAlchemy + Alembic migrations targeting **the platform's internal** PostgreSQL database (`platform-postgres`), with entities: `targets`, `services`, `telemetry_events`, `dependency_edges`, `incidents`, `hypotheses`, `evidence`, `reports`, `audit_events`, `approval_decisions`. Keep ground-truth labels outside the live analysis DB.
3. Update `GET /api/v1/health` to perform an actual read-only internal DB connectivity check (distinguishing internal DB health from target connectivity).
4. Audit model separating target read attempts, successful target reads, failed target reads, blocked target-write attempts, successful target writes, and platform-internal DB writes.
5. FastAPI v1 route skeleton (Pydantic request/response models, validation, correlation IDs, zero generic command/exec/mutation routes).
6. Read-only adapter interface (`read_metrics`, `read_logs`, `read_traces`, `read_change_events`, `read_heartbeats`, `read_service_health`) and fail-closed safety guard abstraction.
7. Phase 2 tests: invalid telemetry rejection, DB persistence & migrations, API validation, write-method rejection, audit recording, internal-vs-target write separation.

### Reminders for Later Phases
- **Phase 3 priority:** Build and validate **Target A** (shop API + PostgreSQL + DB connection exhaustion scenario) end to end before implementing Target B.
- **No fabricated data:** Never claim a test passed without running it, never fake audit records or telemetry, and label simulator telemetry clearly as simulated.
- **Update docs at every phase gate:** Keep `PROJECT_STATUS.md`, `DEVELOPMENT_LOG.md`, `ARCHITECTURE.md`, `HANDOVER.md`, and `README.md` synchronized with actual implementation and test output.
