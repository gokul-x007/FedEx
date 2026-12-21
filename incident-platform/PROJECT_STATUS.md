# Project Status

- **Project / Team:** FedEx × IITM SMART Center Incident Intelligence Platform — Team Nexora (code/API/UI currently use neutral placeholder `"the platform"` pending explicit rename confirmation)
- **Repository location:** `C:\FedEx\incident-platform\` (inside git repo `C:\FedEx`, branch `main`, remote `origin: https://github.com/gokul-x007/FedEx.git`)
- **Current phase:** **Phase 3A — Telemetry Ingestion API** (**implemented and verified — 38/38 backend tests passed; uncommitted**; Phase 3B simulators & read-only adapters not started)
- **Last updated:** 2026-12-21

## Phase Gate Summary

| Phase | Scope | Status |
| :--- | :--- | :--- |
| **Phase 1** | Foundation (monorepo, FastAPI health, React shell, Compose, Postgres container, docs, tests, Vitest upgrade, frontend rebuild docs) | **Complete & pushed** (`2cb5422`, `32edc51`, `242d93e`) |
| **Phase 2 & 2.1** | Telemetry contracts, SQLAlchemy 2.0 + PostgreSQL 16, 10 ORM models, Alembic `0001` & `0002_integrity_hardening`, preflight test, 10 repositories, live DB health | **Complete & committed** (`b2a0b07`, pushed; `0002` NOT applied to `platform_internal`) |
| **Phase 3A** | Inbound telemetry ingestion API (`POST /api/v1/telemetry/events`), single/batch atomic persistence, ownership & idempotency checks, 503 DB error handling, 8 integration tests | **Complete & verified — uncommitted** (`38/38` backend tests passed; `platform-backend` rebuilt & healthy) |
| Phase 3B | Simulators & adapters (Target A shop API + Postgres + exhaustion scenario first; separate failure injector; read-only adapters; then Target B) | **Not started** |
| Phase 4 | Detection (rolling median/MAD baseline, missing-signal, what-changed) & NetworkX dependency graph | Not started |
| Phase 5 | LangGraph investigation workflow, deterministic confidence engine, abstention, optional LLM explanation | Not started |
| Phase 6 | Full React dashboard (timeline replay, Cytoscape.js graph, report, evidence, read-only audit proof) | Not started |
| Phase 7 | Full evaluation (real runs only) + optional Level 2 advisory/approval package after explicit approval | Not started |

## Implemented vs. Planned vs. Outstanding

| Capability | Status | Evidence / Notes |
| :--- | :--- | :--- |
| Universal Pydantic v2 telemetry contracts (6 types) | Implemented & verified | `app/models/telemetry.py`; 14 tests in `test_telemetry_contracts.py` passed |
| SQLAlchemy 2.0 engine, session lifecycle, safe `SELECT 1` probe | Implemented & verified | `app/db/base.py`, `app/db/session.py`; live `database_status: "connected"` |
| 10 PostgreSQL ORM models + Phase 2.1 cross-record integrity | Implemented & verified | `app/db/models.py`; composite UQs/FKs, `target_id` on `hypotheses`/`evidence`, CHECK constraints |
| Alembic migration `0001_initial_schema` | Applied to `platform_internal` | `alembic_version` = `0001_initial_schema` |
| Alembic migration `0002_integrity_hardening` | Verified on disposable DBs & present in `platform-backend` image | **NOT applied** to `platform_internal`; `upgrade → downgrade → upgrade` and preflight preservation tests passed |
| Parameterized repository layer (10 repositories) | Implemented & verified | `app/db/repositories.py`; `RelationshipIntegrityError` exported in `app/db/__init__.py` |
| Inbound telemetry ingestion API (`POST /api/v1/telemetry/events`) | Implemented & verified (uncommitted) | `app/api/telemetry.py`; 8 integration tests in `test_telemetry_ingestion.py` passed on disposable `platform_test_phase3a` |
| Ground-truth label isolation | Implemented & verified | Verified by `test_ground_truth_labels_are_isolated_from_schema_and_repos` |
| Live DB status in `GET /api/v1/health` | Verified on rebuilt `platform-backend` | Returns `phase: 3`, `connected` (live Docker), `not_configured`, or `degraded`/`unavailable` (no credential leak) |
| Read-only target adapters, simulators & isolated failure injector | Not implemented (Phase 3B) | Empty `app/adapters/`, `.gitkeep` placeholders only |
| Detection, NetworkX graph, LangGraph workflow, confidence engine | Not implemented (Phases 4–5) | Empty package dirs only |
| Optional LLM provider (Ollama / Azure OpenAI) | Not implemented (Phase 5) | Config fields exist; default `LLM_PROVIDER=none`; Ollama not installed locally |

## Verification & Git Summary

- **Git commits (pushed to `origin/main`):**
  - `2cb5422` — `Phase 1: establish incident-platform foundation`
  - `32edc51` — `Security: upgrade Vitest and resolve npm advisories`
  - `242d93e` — `Docs: record frontend Docker rebuild and verification`
  - `b2a0b07` — `Phase 2: implement database foundation and integrity hardening`
- **Working tree:** Phase 3A code, `RelationshipIntegrityError` export, tests, and documentation updates are **uncommitted** and **unpushed**.
- **Backend tests (latest executed run — host venv against disposable DBs):**
  - Command: `.\.venv\Scripts\python.exe -m pytest` (in `backend/`)
  - Result: **`38 passed, 0 failed, 0 skipped, 1 warning in 7.86s`**
    - `test_database_and_models.py`: **9 passed**
    - `test_health.py`: **7 passed**
    - `test_telemetry_contracts.py`: **14 passed**
    - `test_telemetry_ingestion.py`: **8 passed**
    - Warning: `StarletteDeprecationWarning` (`httpx` vs `httpx2`, external, non-blocking).
- **Frontend verification:**
  - Inside `platform-frontend` Linux container: `npx tsc --noEmit` → **exit 0**; `npm test` → **`2 passed, 0 failed, 0 skipped`** (`vitest v5.1.2`, `2.54s`). (On Windows host, `tsc --noEmit` passes while `rollup.win32-x64-msvc.node` is blocked by Application Control.)
- **Docker Compose stack (`docker compose ps`):**
  - `platform-postgres` (`postgres:16-alpine`): `(healthy)`, `0.0.0.0:5432->5432/tcp` (`platform_internal` remains at `0001_initial_schema`)
  - `platform-backend` (`incident-platform-backend`): Rebuilt & recreated with Phase 3A, `(healthy)`, `0.0.0.0:8000->8000/tcp`
  - `platform-frontend` (`incident-platform-frontend`): `(healthy)`, `0.0.0.0:5173->5173/tcp`
  - Live `GET http://localhost:8000/api/v1/health` & `GET http://localhost:5173/api/v1/health` → HTTP `200`, `phase: 3`, `status: "ok"`, `database_status: "connected"`.
  - Live `POST http://localhost:8000/api/v1/telemetry/events` with `{"events":[]}` → HTTP `422` (validation enforced, no DB write).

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
