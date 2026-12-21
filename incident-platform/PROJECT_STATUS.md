# Project Status

- **Project / Team:** FedEx × IITM SMART Center Incident Intelligence Platform — Team Nexora (code/API/UI currently use neutral placeholder `"the platform"` pending explicit rename confirmation)
- **Repository location:** `C:\FedEx\incident-platform\` (inside git repo `C:\FedEx`, branch `main`, remote `origin: https://github.com/gokul-x007/FedEx.git`)
- **Current phase:** **Phase 2 & Phase 2.1 — Contracts, Database Foundation & Integrity Hardening** (**complete and verified — 30/30 backend tests passed; uncommitted; ready for local commit and Phase 3 approval**)
- **Last updated:** 2026-12-21

## Phase Gate Summary

| Phase | Scope | Status |
| :--- | :--- | :--- |
| **Phase 1** | Foundation (monorepo, FastAPI health, React shell, Compose, Postgres container, docs, tests, Vitest upgrade, frontend rebuild docs) | **Complete & pushed** (`2cb5422`, `32edc51`, `242d93e`) |
| **Phase 2 & 2.1** | Telemetry contracts (6 types), SQLAlchemy 2.0 + PostgreSQL 16, 10 ORM models, Alembic `0001` & `0002_integrity_hardening`, preflight preservation test, 10 repositories with cross-record validation, live DB health check, tests | **Complete & verified — uncommitted** (`30/30` backend tests passed; `0002` NOT applied to `platform_internal`; `platform-backend` container rebuilt at `0002` head) |
| Phase 3 | Simulators & adapters (Target A shop API + Postgres + exhaustion scenario first; separate failure injector; then Target B) | **Not started** |
| Phase 4 | Detection (rolling median/MAD baseline, missing-signal, what-changed) & NetworkX dependency graph | Not started |
| Phase 5 | LangGraph investigation workflow, deterministic confidence engine, abstention, optional LLM explanation | Not started |
| Phase 6 | Full React dashboard (timeline replay, Cytoscape.js graph, report, evidence, read-only audit proof) | Not started |
| Phase 7 | Full evaluation (real runs only) + optional Level 2 advisory/approval package after explicit approval | Not started |

## Implemented vs. Planned vs. Outstanding

| Capability | Status | Evidence / Notes |
| :--- | :--- | :--- |
| Universal Pydantic v2 telemetry contracts (6 types) | Implemented & verified (uncommitted) | `app/models/telemetry.py`; 14 tests in `test_telemetry_contracts.py` passed |
| SQLAlchemy 2.0 engine, session lifecycle, safe `SELECT 1` probe | Implemented & verified (uncommitted) | `app/db/base.py`, `app/db/session.py`; live `database_status: "connected"` |
| 10 PostgreSQL ORM models + Phase 2.1 cross-record integrity | Implemented & verified (uncommitted) | `app/db/models.py`; composite UQs/FKs, `target_id` on `hypotheses`/`evidence`, CHECK constraints |
| Alembic migration `0001_initial_schema` | Applied to `platform_internal` | `alembic_version` = `0001_initial_schema` |
| Alembic migration `0002_integrity_hardening` | Verified on disposable DBs & present in `platform-backend` image | **NOT applied** to `platform_internal`; `upgrade → downgrade → upgrade` passed on `platform_test_phase2` |
| Migration `0002` preflight abort/preservation test | Implemented & verified (uncommitted) | `test_migration_0002_preflight_aborts_and_preserves_legacy_data` passed on disposable `platform_test_phase2_preflight` |
| Parameterized repository layer (10 repositories) | Implemented & verified (uncommitted) | `app/db/repositories.py`; includes `RelationshipIntegrityError` (not yet re-exported from `app/db/__init__.py`) |
| Ground-truth label isolation | Implemented & verified (uncommitted) | Verified by `test_ground_truth_labels_are_isolated_from_schema_and_repos` |
| Live DB status in `GET /api/v1/health` | Verified on rebuilt `platform-backend` | Returns `connected` (live Docker), `not_configured`, or `degraded`/`unavailable` (no credential leak) |
| `.gitignore` / `.dockerignore` for `backend/build/` | Completed (uncommitted) | Added `backend/build/` (`.gitignore`) and `backend/build` (`.dockerignore`); directory preserved on disk (not deleted) |
| Read-only target adapters & safety guard | Not implemented (Phase 3) | Empty `app/adapters/` |
| Simulators (Target A / Target B) & isolated failure injector | Not implemented (Phase 3) | `.gitkeep` placeholders only |
| Detection, NetworkX graph, LangGraph workflow, confidence engine | Not implemented (Phases 4–5) | Empty package dirs only |
| Optional LLM provider (Ollama / Azure OpenAI) | Not implemented (Phase 5) | Config fields exist; default `LLM_PROVIDER=none`; Ollama not installed locally |

## Verification & Git Summary

- **Git commits (all 3 pushed to `origin/main`):**
  - `2cb5422` — `Phase 1: establish incident-platform foundation`
  - `32edc51` — `Security: upgrade Vitest and resolve npm advisories`
  - `242d93e` — `Docs: record frontend Docker rebuild and verification`
- **Working tree:** Phase 2 and Phase 2.1 code, migrations, tests, ignore rules, and documentation updates are **uncommitted** and **unpushed**.
- **Backend tests (latest executed run — host venv against disposable DBs):**
  - Command: `.\.venv\Scripts\python.exe -m pytest` (in `backend/`)
  - Result: **`30 passed, 0 failed, 0 skipped, 1 warning in 12.33s`**
    - `test_database_and_models.py`: **9 passed** (includes `upgrade → downgrade → upgrade` on `platform_test_phase2` and preflight abort/preservation on `platform_test_phase2_preflight`)
    - `test_health.py`: **7 passed**
    - `test_telemetry_contracts.py`: **14 passed**
    - Warning: `StarletteDeprecationWarning` (`httpx` vs `httpx2`, external, non-blocking).
- **Migration status:**
  - Host repository head (`alembic heads`): **`0002_integrity_hardening (head)`**
  - Disposable DB verification: `upgrade → downgrade → upgrade` passed on `platform_test_phase2`; preflight abort & legacy row preservation passed on `platform_test_phase2_preflight`; both disposable DBs dropped cleanly.
  - Live internal DB `platform_internal` (owner role `platform_dev`): **`0001_initial_schema`** (`0002` NOT applied).
  - Running `platform-backend` container: rebuilt with Phase 2.1 (`alembic heads` → `0002_integrity_hardening (head)`, `alembic current` → `0001_initial_schema`).
- **Frontend verification (latest run):**
  - Host Windows: `npx.cmd tsc --noEmit` → **exit 0**; `npm.cmd run build` and `npm.cmd test` blocked by Windows Application Control policy on `rollup.win32-x64-msvc.node` (`ERR_DLOPEN_FAILED`).
  - Inside `platform-frontend` Linux container: `npx tsc --noEmit` → **exit 0**; `npm run build` → **exit 0** (`vite v6.4.6`, 29 modules, `2.95s`); `npm test` → **2 passed, 0 failed, 0 skipped** (`vitest v5.1.2`, `4.51s`).
- **Docker Compose stack (`docker compose config -q` exit 0; `docker compose ps`):**
  - `platform-postgres` (`postgres:16-alpine`): `(healthy)`, `0.0.0.0:5432->5432/tcp`
  - `platform-backend` (`incident-platform-backend`): Rebuilt & recreated, `(healthy)`, `0.0.0.0:8000->8000/tcp`
  - `platform-frontend` (`incident-platform-frontend`): `(healthy)`, `0.0.0.0:5173->5173/tcp`
  - Live `GET http://localhost:8000/api/v1/health` & `GET http://localhost:5173/api/v1/health` → HTTP `200`, `phase: 2`, `status: "ok"`, `database_status: "connected"`.

## Known Issues & Non-Blocking Items

1. **Uncommitted Phase 2 / 2.1 work:** All Phase 2, Phase 2.1, preflight regression test, ignore-rule, and doc updates remain uncommitted and unpushed.
2. **Migration `0002` intentionally NOT applied to `platform_internal`:** `platform_internal` remains at `0001_initial_schema`.
3. **Windows Application Control blocks native `.node` & `pip.exe` on host:** Host `npm.cmd run build` / `npm.cmd test` fail on `rollup.win32-x64-msvc.node` (workaround: run inside `platform-frontend` container); host `pip.exe` blocked (workaround: `.\.venv\Scripts\python.exe -m ...`).
4. **Package export gap (optional):** `RelationshipIntegrityError` is defined in `app/db/repositories.py` and imported directly there, not re-exported in `app/db/__init__.py`.
5. **`backend/build/` preserved on disk:** Contains 19 generated packaging files; ignored via `.gitignore` and excluded via `.dockerignore`.
6. **PowerShell blocks `npm.ps1`:** Always use `npm.cmd` and `npx.cmd`.
7. **Docker Desktop User PATH:** Installed at `C:\Users\gokul\AppData\Local\Programs\DockerDesktop\resources\bin` (User PATH only).
8. **Starlette deprecation warning:** `starlette.testclient` warns about `httpx` vs `httpx2` (external, non-blocking).
9. **Product naming confirmation:** Code/API/UI use `"the platform"` while project header names Team `Nexora`.
10. **Optional LLM not installed:** Ollama is not installed locally; `LLM_PROVIDER=none` remains default.
11. **Manual browser visual check not automated:** HTTP probes verified serving/proxy only.
