# Project Status

- **Product name:** the platform (neutral placeholder — no branding invented)
- **Repository location:** `C:\FedEx\incident-platform\` (inside git repo `C:\FedEx`, branch `main`, remote `origin: https://github.com/gokul-x007/FedEx.git`, no commits yet)
- **Current phase:** **Phase 1 — Foundation** (completed and verified; stopped awaiting explicit approval for Phase 2)
- **Last updated:** 2026-12-19

## Phase Gate Summary

| Phase | Scope | Status |
| :--- | :--- | :--- |
| **Phase 1** | Foundation (monorepo, FastAPI health, React shell, Compose, Postgres container, docs, tests) | **Complete — awaiting approval** |
| Phase 2 | Contracts, Pydantic telemetry model, SQLAlchemy/Alembic DB entities, audit model, read-only adapter interface & safety guard | Not started |
| Phase 3 | Simulators & adapters (Target A shop API + Postgres + exhaustion scenario first; separate failure injector; then Target B) | Not started |
| Phase 4 | Detection (rolling median/MAD baseline, missing-signal, what-changed) & NetworkX dependency graph | Not started |
| Phase 5 | LangGraph investigation workflow, deterministic confidence engine, abstention, optional LLM explanation | Not started |
| Phase 6 | Full React dashboard (timeline replay, Cytoscape.js graph, report, evidence, read-only audit proof) | Not started |
| Phase 7 | Full evaluation (real runs only) + optional Level 2 advisory/approval package after explicit approval | Not started |

## Implemented vs. Planned vs. Unverified (End of Phase 1)

| Capability | Status | Evidence |
| :--- | :--- | :--- |
| Monorepo structure under `C:\FedEx\incident-platform\` | Implemented | Created with empty package skeletons for later phases |
| FastAPI backend with `GET /api/v1/health`, CORS, correlation-ID middleware | Implemented & verified | 6/6 pytest passed; live HTTP 200 on `:8000` and proxied `:5173` |
| Pydantic `BaseSettings` config with secret redaction helper (`public_summary`) | Implemented & verified | Tested in `test_settings_public_summary_hides_secrets`; container logs show no secrets |
| React + TypeScript + Vite + Tailwind CSS minimal health shell | Implemented & verified | `tsc --noEmit` passed; `vite build` passed; 2/2 Vitest tests passed |
| Docker Compose baseline (`postgres`, `backend`, `frontend`) | Implemented & verified | All 3 containers `healthy` via `docker compose ps` |
| PostgreSQL container (platform internal store) | Running (container healthy) | `postgres:16-alpine` (16.16) healthy on `:5432` |
| Application PostgreSQL connectivity / ORM / migrations | Not implemented (Phase 2) | Health endpoint honestly returns `"not_configured_in_phase_1"` |
| Telemetry models, read-only adapters, safety guard, audit persistence | Not implemented (Phase 2) | Empty package dirs only |
| Simulators (Target A / Target B) & isolated failure injector | Not implemented (Phase 3) | `.gitkeep` placeholders only |
| Detection, NetworkX graph, LangGraph workflow, confidence engine | Not implemented (Phases 4–5) | Empty package dirs only |
| Optional LLM provider (Ollama / Azure OpenAI) | Not implemented (Phase 5) | Config fields exist; default `LLM_PROVIDER=none`; Ollama not installed locally |

## Actual Verification Summary (Phase 1 & Finalization Review)

- **Backend tests:** `.\.venv\Scripts\python.exe -m pytest` → **6 passed, 1 warning** (initial: `3.64s`; finalization re-run: `0.42s`)
  - Warning: `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`
- **Frontend typecheck:** `npx.cmd tsc --noEmit` → **exit 0** (0 errors; re-verified post-Vitest upgrade)
- **Frontend build:** `npm.cmd run build` → **exit 0** (`vite v6.4.6`, 29 modules, built in `829ms`; re-verified post-Vitest upgrade)
- **Frontend tests:** `npm.cmd test` → **2 passed** (`vitest v5.1.2`, `src/tests/App.test.tsx`, `1.05s`)
- **Frontend security audit:** `npm.cmd audit` → **exit 0**, **`found 0 vulnerabilities`** (resolved via targeted `npm.cmd install -D vitest@^5.1.2`; no `--force` used)
- **Docker Compose config:** `docker compose config` → **exit 0**
- **Docker Compose up & health:** all 3 containers running and **`healthy`**; `frontend` image rebuilt and container recreated after `32edc51` (`backend` and `postgres` untouched, Up 20 minutes)
  - `platform-postgres`: Up 20 minutes, `(healthy)`, `0.0.0.0:5432->5432/tcp`
  - `platform-backend`: Up 20 minutes, `(healthy)`, `0.0.0.0:8000->8000/tcp`
  - `platform-frontend`: Rebuilt & recreated (Up, `(healthy)`), `0.0.0.0:5173->5173/tcp`; `npm install` during image build reported `found 0 vulnerabilities`; `vitest` inside container verified as `5.1.2`
- **Live HTTP checks (post-rebuild):**
  - `GET http://localhost:5173/` → `200`, `<title>the platform</title>` present
  - `GET http://localhost:8000/api/v1/health` → `200`, `X-Request-ID` echoed, `database_status: "not_configured_in_phase_1"`
  - `GET http://localhost:5173/api/v1/health` → `200` (Vite proxy → `http://backend:8000` verified)
- **`.gitignore` audit:** Verified with `git check-ignore -v` across `.env`, `.env.local`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `*.egg-info/`, `node_modules/`, `dist/`, `coverage/`, `*.tsbuildinfo`, `postgres_data/`, `*.log`, `*.pem`. Confirmed `.env.example` remains trackable and no `.env` exists.
- **Secret / credential scan:** Scanned all 44 project files (including `package-lock.json` for auth tokens/keys). **Zero real credentials, API keys, tokens, or sensitive local configs found.** Only intentional local dev placeholders (`change_me_local_dev_only` in `.env.example` and `docker-compose.yml`), blank `# AZURE_OPENAI_API_KEY=` comment, `SecretStr` field definitions, and dummy test strings in `test_health.py` exist.
- **Git commits (local only, not pushed):**
  - `2cb5422` — `Phase 1: establish incident-platform foundation`
  - `32edc51` — `Security: upgrade Vitest and resolve npm advisories`

## npm Audit Resolution

All 3 previous dev-only advisories (`tinypool` critical, `vitest` critical transitive, `@vitest/mocker` moderate) have been **resolved** by upgrading `vitest` from `^3.0.5` (`3.2.7`) to `^5.1.2` (`5.1.2`) without `--force`:

- `npm.cmd install -D vitest@^5.1.2` → added 1 package, removed 22 packages, changed 9 packages, audited 162 packages
- `npm.cmd audit` → **`found 0 vulnerabilities`** (exit 0)
- `platform-frontend` Docker image rebuilt with updated `package-lock.json` → `added 154 packages, and audited 161 packages` — **`found 0 vulnerabilities`** (`vitest@5.1.2` verified inside container)

## Known Issues & Non-Blocking Findings

1. **Windows Application Control blocks `backend\.venv\Scripts\pip.exe`:** Direct execution failed with `ApplicationFailedException`. Workaround verified: use `.\.venv\Scripts\python.exe -m pip` and `.\.venv\Scripts\python.exe -m pytest`.
2. **PowerShell blocks `npm.ps1`:** Execution policy prevents running `npm`. Workaround verified: use `npm.cmd` and `npx.cmd`.
3. **Docker Desktop User PATH:** Installed at `C:\Users\gokul\AppData\Local\Programs\DockerDesktop\resources\bin` (in User PATH, not Machine PATH). Existing shells need a restart or PATH prepend.
4. **Uncommitted doc updates:** `PROJECT_STATUS.md` and `DEVELOPMENT_LOG.md` updated locally after the frontend Docker rebuild (uncommitted, awaiting instruction).
5. **Local commits only:** `2cb5422` and `32edc51` are local on `main`; **not pushed** to `origin`.
6. **Starlette deprecation warning:** `starlette.testclient` warned that using `httpx` is deprecated in favor of `httpx2` (versions installed: `fastapi 0.168.3`, `starlette 1.11.1`, `httpx 0.29.0`). Non-blocking for Phase 1.
7. **Browser UI visual check not automated:** HTTP fetch confirmed frontend serves the SPA and proxies `/api/v1/health`; manual browser inspection recommended.
8. **Optional LLM not installed:** Ollama is not installed on the host. Core platform works without any LLM.
9. **npm allow-scripts notice:** Host `npm.cmd install` noted `esbuild@0.25.12` postinstall script is not yet covered by `allowScripts` (non-blocking; build and tests pass).
