# Development Log

Chronological record of inspections, implementation decisions, commands executed, and actual outcomes.

---

## 2026-12-19 — Initial Inspection (Pre-Phase 1)

- Inspected `C:\FedEx`: empty git repository on branch `main`, remote `origin` = `https://github.com/gokul-x007/FedEx.git`, no commits, no `AGENTS.md`.
- Runtimes detected: Python `3.13.15`, Node `v24.19.0`, `npm.cmd 11.17.0` (`npm.ps1` blocked by PowerShell policy).
- Docker Desktop and local PostgreSQL were not present at initial inspection; Ollama was not installed.
- Ports `5432, 5433, 8000, 8080, 5173, 3000, 11434` were free.
- Proposed Phase 1 plan under `C:\FedEx\incident-platform\` and paused for user approval.

---

## 2026-12-19 — Environment Reinspection (Post-Docker Desktop Install)

User approved Phase 1 and noted Docker Desktop had been installed. Re-ran environment checks:

- **Python:** `Python 3.13.15`, `pip 26.2.1`
- **Node.js / npm:** `v24.19.0` / `npm.cmd 11.17.0`
- **WSL:** `wsl -l -v` showed `Ubuntu` (`Stopped`, WSL `2`) and `docker-desktop` (`Running`, WSL `2`).
- **Docker CLI initial shell check:** `docker` not found because pre-existing terminal did not inherit updated User `PATH`.
- **Docker Desktop located at:** `C:\Users\gokul\AppData\Local\Programs\DockerDesktop\resources\bin` (present in User `PATH`, absent in Machine `PATH`).
- **Docker checks with refreshed User `PATH`:**
  - `docker --version` → `Docker version 29.10.2, build 57d3ebd`
  - `docker compose version` → `Docker Compose version v5.8.1`
  - `docker info --format '{{.ServerVersion}} | {{.OperatingSystem}} | {{.OSType}} | {{.Architecture}}'` → `29.10.2 | Docker Desktop | linux | x86_64`
- **PostgreSQL (host):** Not installed separately (expected — running in Docker container).
- **Ports:** `5432, 5433, 8000, 8080, 5173, 3000, 11434` all free.
- **Git:** Branch `main`, no commits yet, remote `origin` = `https://github.com/gokul-x007/FedEx.git`.

---

## 2026-12-19 — Phase 1 Implementation

Created monorepo strictly inside `C:\FedEx\incident-platform\`:

- Root config & Docker: `.env.example`, `.gitignore`, `.dockerignore`, `docker-compose.yml`, `docker/backend.Dockerfile`, `docker/frontend.Dockerfile`.
- Backend: `pyproject.toml`, `app/core/config.py`, `app/main.py`, `tests/test_health.py`, plus empty `__init__.py` package skeletons (`api`, `adapters`, `detection`, `graph`, `investigation`, `confidence`, `models`, `db`, `llm`, `audit`).
- Frontend: `package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `src/index.css`, `src/vite-env.d.ts`, `src/main.tsx`, `src/App.tsx`, `src/tests/setup.ts`, `src/tests/App.test.tsx`.
- Placeholders: `simulators/shop-api/.gitkeep`, `simulators/website-api/.gitkeep`, `simulators/database/.gitkeep`, `failure-injector/.gitkeep`, `docs/.gitkeep`.

### Key Phase 1 Design Decisions
1. **Honest DB status:** `GET /api/v1/health` returns `"database_status": "not_configured_in_phase_1"`. Even though the internal `postgres` container runs and passes `pg_isready`, backend code does not open a DB connection in Phase 1.
2. **Correlation-ID sanitization:** Inbound `X-Request-ID` is accepted only if matching `^[A-Za-z0-9._-]{1,128}$`; otherwise a fresh UUIDv4 is generated.
3. **Secret-safe config logging:** `Settings` uses `SecretStr` for `database_url` and `azure_openai_api_key`, and startup logs only `public_summary()`.
4. **Docker build hygiene:** Added `.dockerignore` before running `docker compose up --build -d` so `backend/.venv` and `frontend/node_modules` are excluded from build context.
5. **Dual-mode Vite proxy:** `vite.config.ts` proxies `/api` to `process.env.VITE_PROXY_TARGET || "http://127.0.0.1:8000"`. Compose sets `VITE_PROXY_TARGET=http://backend:8000`.
6. **No invented branding:** UI, page title, API, and docs refer strictly to `"the platform"`.

---

## 2026-12-19 — Phase 1 Verification Results

### Backend
- **Attempt 1 (failed):** `python -m venv .venv` succeeded and upgraded `pip` to `26.3.1`, but `.\.venv\Scripts\pip.exe install -e ".[dev]"` failed:
  `Program 'pip.exe' failed to run: An Application Control policy has blocked this file` (`ApplicationFailedException`).
- **Attempt 2 (passed):** Ran via interpreter module:
  `.\.venv\Scripts\python.exe -m pip install -e ".[dev]"` → **exit 0**.
  Installed key packages: `fastapi-0.168.3`, `pydantic-2.14.4`, `pydantic-settings-2.16.4`, `uvicorn-0.58.0`, `starlette-1.11.1`, `httpx-0.29.0`, `pytest-9.2.0`, `incident-platform-backend-0.1.0`.
- `.\.venv\Scripts\python.exe -m pytest` → **6 passed, 1 warning in 3.64s**
  - `test_health_endpoint_defaults` PASSED
  - `test_health_preserves_valid_request_id` PASSED
  - `test_health_replaces_invalid_request_id` PASSED
  - `test_health_reflects_configured_llm_provider` PASSED
  - `test_settings_public_summary_hides_secrets` PASSED
  - `test_cors_allows_configured_origin` PASSED
  - Warning: `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`

### Frontend
- `npm.cmd install` → **exit 0** (added 176 packages; reported `3 vulnerabilities (1 moderate, 2 critical)` and deprecated `whatwg-encoding@3.1.1`).
- `npm.cmd run build` → **exit 0** (`vite v6.4.6`, 29 modules, built in `908ms`).
- `npx.cmd tsc --noEmit` → **exit 0**.
- `npm.cmd test` → **exit 0** (`vitest v3.2.7`, 1 test file passed, 2 tests passed in `1.88s`).

### Docker Compose
- `docker compose config` → **exit 0**.
- `docker compose up --build -d` → **exit 0** (images `incident-platform-backend` and `incident-platform-frontend` built; network `incident-platform_platform_internal` and volume `incident-platform_postgres_internal_data` created).
- `docker compose ps` → all 3 containers running and `(healthy)`:
  - `platform-postgres` (`postgres:16-alpine`, PostgreSQL `16.16`) — `:5432`
  - `platform-backend` (`incident-platform-backend`) — `:8000`
  - `platform-frontend` (`incident-platform-frontend`) — `:5173`
- Live HTTP probes:
  - `GET http://localhost:8000/api/v1/health` → `200`, `X-Request-ID: 0a5f79aa-8fcf-47cc-a6ef-74e1f9f8b15d`, `database_status: "not_configured_in_phase_1"`
  - `GET http://localhost:5173/` → `200`, `<title>the platform</title>` present
  - `GET http://localhost:5173/api/v1/health` → `200`, `X-Request-ID: 3961dbb7-0641-411c-8bde-8e24a60e3424`, matching JSON payload via Vite proxy to `http://backend:8000`.
- Container logs reviewed: clean startup, PostgreSQL `16.16` ready, backend logged non-sensitive `public_summary` only, Vite ready in `627 ms`.

---

## 2026-12-19 — Phase 1 Finalization Review

Completed pre-Phase 2 review across all 44 project files:

1. **`.gitignore` verification:** Checked with `git check-ignore -v`. Confirmed `.env`, `.env.local`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `*.egg-info/`, `node_modules/`, `dist/`, `postgres_data/`, `*.log`, and `*.pem` are excluded while `.env.example` remains trackable. Found `coverage/` was not ignored; added `coverage/` and `*.tsbuildinfo` to `.gitignore`. Verified no `.env` file exists.
2. **Secret / credential scan:** Pattern-scanned all 43 non-lockfile files and scanned `frontend/package-lock.json` for auth tokens/API keys. Result: **0 real credentials, API keys, tokens, or sensitive local configs**. Only intentional local-dev placeholders (`change_me_local_dev_only`), commented `# AZURE_OPENAI_API_KEY=`, `SecretStr` field names, and synthetic pytest values (`super-secret`, `top-secret-key`) were matched.
3. **`npm.cmd audit` investigation (no `--force` run, dependencies unchanged):**
   - `tinypool@1.1.1` (`<=2.1.1`) — **critical** (`GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`)
   - `vitest@3.2.7` (`0.0.95 - 4.1.10`) — **critical** (transitive via `tinypool` and `@vitest/mocker`)
   - `@vitest/mocker@3.2.7` (`<=4.1.11`) — **moderate** (`GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`)
   - All three are `devDependencies` only (absent from production `dist/`).
   - `npm.cmd view vitest@5.1.2 peerDependencies` confirmed compatibility with `vite@6.4.6` (`^6.4.0`), `jsdom`, and Node `v24.19.0`.
   - Recommended safe fix (pending user approval): targeted `npm.cmd install -D vitest@^5.1.2` + re-run typecheck/build/tests instead of blind `npm audit fix --force`.
4. **Re-verification results:**
   - Backend: `.\.venv\Scripts\python.exe -m pytest` → **6 passed, 1 warning in 0.42s**
   - Frontend: `npx.cmd tsc --noEmit` → **exit 0**; `npm.cmd run build` → **exit 0** (`860ms`); `npm.cmd test` → **2 passed in 1.69s**
   - Docker Compose: `docker compose ps` → `platform-postgres`, `platform-backend`, `platform-frontend` all `Up 5 minutes (healthy)`.
5. **Local Git commit:** Staged `incident-platform/` (44 files) and committed locally on `main` (not pushed).

---

## 2026-12-19 — Targeted Vitest Security Upgrade

User approved the targeted dev-dependency upgrade only (no `--force`, no commit/push, no Phase 2):

- Command: `npm.cmd install -D vitest@^5.1.2` in `C:\FedEx\incident-platform\frontend` → **exit 0**
  - Output: `added 1 package, removed 22 packages, changed 9 packages, and audited 162 packages in 6s` — **`found 0 vulnerabilities`**
  - Diff in `frontend/package.json`: `"vitest": "^3.0.5"` → `"vitest": "^5.1.2"` (1 line).
  - Non-blocking warning: `esbuild@0.25.12` postinstall script not yet covered by `allowScripts`.
- Verification results:
  - `npx.cmd tsc --noEmit` → **exit 0**
  - `npm.cmd run build` → **exit 0** (`vite v6.4.6`, 29 modules, built in `829ms`, identical asset sizes)
  - `npm.cmd test` → **exit 0** (`vitest v5.1.2`, 1 test file passed, **2 passed** in `1.05s`)
  - `npm.cmd audit` → **exit 0** (**`found 0 vulnerabilities`**)
- Note: Running `platform-frontend` Docker container still holds the image built from commit `2cb5422` (`vitest@3.2.7`) until the next Compose rebuild.
- Git: Changes left **uncommitted** and **unpushed** as instructed.

---

## 2026-12-19 — Frontend Docker Rebuild & Stack Verification

Following local commit `32edc51`, rebuilt and recreated **only** the `frontend` service (`backend` and `postgres` untouched):

- Inspected Compose services: `postgres`, `backend`, `frontend`.
- Commands:
  - `docker compose build frontend` → **exit 0** (`added 154 packages, and audited 161 packages in 28s` — **`found 0 vulnerabilities`**)
  - `docker compose up -d --no-deps frontend` → **exit 0** (only `platform-frontend` recreated)
- Container status (`docker compose ps`):
  - `platform-postgres`: Up 20 minutes `(healthy)` (`0.0.0.0:5432->5432/tcp`)
  - `platform-backend`: Up 20 minutes `(healthy)` (`0.0.0.0:8000->8000/tcp`)
  - `platform-frontend`: Up 16 seconds `(healthy)` (`0.0.0.0:5173->5173/tcp`)
- `docker exec platform-frontend node -p "require('./node_modules/vitest/package.json').version"` → **`5.1.2`**
- Live HTTP checks:
  - `GET http://localhost:5173/` → **HTTP 200** (`<title>the platform</title>` present)
  - `GET http://localhost:8000/api/v1/health` → **HTTP 200**, `X-Request-ID: 833dffc4-482b-4837-9858-919d6cadc8b7`, `database_status: "not_configured_in_phase_1"`
  - `GET http://localhost:5173/api/v1/health` → **HTTP 200**, `X-Request-ID: 211b1271-5a7c-412c-b360-8e06ad6e621f`, matching JSON payload via frontend Vite proxy
- Logs (`docker compose logs --tail=20 frontend backend postgres`): **0 startup errors**. `vite v6.4.6` ready in `872 ms`; PostgreSQL ready; backend returning `200 OK` on health checks.
- Note: These doc updates were left **uncommitted** and **unpushed**.

---

## Next Gate

Stopped after frontend Docker rebuild and stack verification. Waiting for explicit user approval to start **Phase 2 — Contracts and database**.
