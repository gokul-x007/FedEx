# Project Status

> Phase 6B source adds failure-aware worker health, bounded telemetry bridge streaming, loopback-by-default demo port bindings and frontend read timeouts. Non-destructive backend regression **100 passed, 2 skipped**, plus one standalone test passed; focused worker/bridge checks **15 passed**; frontend **29 passed**, type check and build passed. Two database/ingestion modules with database-dropping fixtures were excluded, except the standalone test. Live nine-container stack was healthy and fixture GETs worked, but existing published ports were bound to all interfaces. Source changes are not deployed; authentication/authorization and browser visual verification remain outstanding. No live fault injection or provider request was made.

> Phase 6A source implements a separately scheduled internal-only automatic detection worker with bounded target batches, changed-telemetry filtering, transaction locks and per-target failure isolation. Backend regression **110 passed, 2 skipped, 1 deselected** (destructive downgrade test excluded); frontend **27 passed**, type check and build passed. Eight existing containers healthy; development database at `0002_integrity_hardening`; network isolation checked. The worker and phase-6 health metadata are not deployed, so live automatic detection and recovery remain unverified. The two simulator tests were not run; no fault injection or live LLM call occurred.

> Phase 5E source improves body-content typography and wrapping, adds 25-event evidence pagination and GET-only recovery for failed reads, and requires a fresh report read before retrying an uncertain review. Type check, 27 frontend tests and build passed; live fixtures verified by GET only. Browser desktop/tablet/mobile and 100% zoom verification remains outstanding; source not deployed in this session. No backend changes, dependencies or migrations.

> Phase 5D source redesign: violet/coral light identity, data-derived incident mix, persistent incident workspace and focused investigation/report navigation. Type check, 22 frontend tests and production build passed. Both live fixture journeys were checked through proxy GETs, with no mutation or LLM request. Desktop, tablet and mobile visual/keyboard checks remain outstanding because browser automation was unavailable; source not deployed in this session.

> Phase 5C source implements report history and generation, standalone evidence-based reports, recommendation packages and confirmed record-only human reviews. Type check and build passed; 18 frontend tests passed. Both live report fixtures were verified by GET only. Reviewer identity is unverified and no remediation is executed. Phase 5C source has not been deployed or visually inspected in this session; desktop/mobile verification and final submission checks remain.

> Phase 5B source: investigation detail, explicit start/refresh, snapshot history, stage, hypothesis, evidence, timeline, causal, dependency, recovery and provider views are implemented. Type check and build passed; 10 frontend tests passed. Live GET-only checks confirmed the diagnosed 0.70 and inconclusive 0.00/leading 0.55 fixtures. No live investigation POST was run. Browser desktop/mobile verification remains outstanding for these changes. Phase 5C reporting and approval UI remains pending.

> Phase 5A: frontend monitoring foundation implemented with platform health, incident dashboard, register, filters and detail. Frontend type check and production build passed; 4 tests passed. Live Vite proxy returned health and six incidents with matching detail. Browser desktop/mobile rendering was not verified because browser automation was unavailable. Target/service health and telemetry listing APIs are absent; incident counts cover at most 500 records. Phase 5B investigation and Phase 5C report/approval workflows remain future work.

> Phase 4C source implementation, 2026-12-22: deterministic snapshot-bound reports, advisory recommendations and record-only approval/rejection are implemented. Full backend **104 passed, 2 skipped, 1 warning in 48.33s**. Eight existing containers were healthy; Phase 4C source has not been deployed to them in this task. No new migration was required. Reviewer identity is self-declared and not authenticated; approval never executes remediation. Prior Gemini/Groq live adapter and Gemini end-to-end results were provided by the user and not rerun here. Groq live end-to-end and live budget exhaustion remain unverified.

> Phase 4B completion verification, 2026-12-22: Gemini and Groq structured advisory adapters, persistent daily request/token-reservation budgets, locally controlled evidence validation and causal reasoning are implemented and deployed. Focused suite **37 passed in 6.01s**; full backend **96 passed, 2 skipped in 66.73s**, each with one existing warning. The prior live simulator run passed in 53.73s; final deployed logic was verified by refreshing that recovered incident. Both health and metric incidents are closed. All eight containers are healthy. Cloud provider verification remains pending because neither provider is configured.

> Phase 4B final integration update: timestamped dependency observations and bounded in-window retrieval are deployed. Optional Groq structured advisory support is implemented and mocked; the live deployment has no Groq credentials or model configured. Focused investigation/provider/collection tests **26 passed in 5.32s**. Full backend **85 passed, 2 skipped in 49.96s**. Local simulator retry **1 passed in 61.04s**, with an inconclusive two-hypothesis investigation and both incidents later closed. Eight services healthy. Free-form LLM text is advisory and cannot be proven factually grounded by ID validation alone.

> Target A integration deployed 2026-12-21. Shared metric normalization, fixed GET dependency collection and target-scoped idempotent persistence are live. Focused tests **41 passed in 43.54s**; full backend after the rule-version change **80 passed, 2 skipped in 43.51s**; each had one existing Starlette warning. Eight containers are healthy. One configuration edge was first observed at 12:53 UTC, after the recovered 12:27 incident, whose refreshed investigation remains inconclusive. The unique edge table retains only the first observation timestamp.

> Phase 4B evidence hardening adds per-type retrieval budgets, directed dependency-based cross-service correlation, structured observed/inferred chain steps, and explicit fingerprint-deduplicated refresh with audit history. The recovered development incident was reinvestigated and remains inconclusive because its database-service metrics lack a persisted dependency link and the acquisition-error wording does not establish capacity exhaustion. Updated source has not been deployed to the running backend.

> Final verification: focused investigation **6 passed, 1 warning in 5.87s**; complete backend **75 passed, 2 skipped, 1 warning in 47.39s**. The skipped tests are opt-in live simulator tests.

> Phase 4B investigation is implemented as a bounded deterministic snapshot with persisted hypotheses, evidence and audit stages. Focused tests: 3 passed after the final isolation adjustment. Full backend: 72 passed, 2 opt-in live tests skipped before that adjustment. The existing recovered development incident returned inconclusive and remains closed. LLM providers and Phase 4C reporting remain unimplemented.

> Phase 4A live verification, 2026-12-21: **1 passed in 45.22s**. Healthy baseline produced no new incidents. Simulated degradation created one high-severity service-health incident with four linked evidence records. Repeated detection created no duplicate; recovery closed the incident and retained all four records. All eight services were healthy afterward.

> Deployment update, 2026-12-21: development migration `0002_integrity_hardening` applied successfully and backend/collector rebuilt. Eight services are healthy. Fresh health status persistence is verified. Normal live detection twice returned no findings; abnormal incident, evidence, detail and recovery verification remain pending naturally occurring evidence. Earlier status statements below describe previous snapshots.

- **Project / Team:** FedEx × IITM SMART Center Incident Intelligence Platform — Team Nexora (code/API/UI currently use neutral placeholder `"the platform"` pending explicit rename confirmation)
- **Repository location:** `C:\FedEx\incident-platform\` (inside git repo `C:\FedEx`, branch `main`, remote `origin: https://github.com/gokul-x007/FedEx.git`)
- **Current phase:** **Phase 4A — incident detection and classification**, verified against the isolated revision `0002` database; development deployment pending explicit migration approval.
- **Last updated:** 2026-12-21

## Phase Gate Summary

| Phase | Scope | Status |
| :--- | :--- | :--- |
| **Phase 1** | Foundation (monorepo, FastAPI health, React shell, Compose, Postgres container, docs, tests, Vitest upgrade, frontend rebuild docs) | **Complete & pushed** (`2cb5422`, `32edc51`, `242d93e`) |
| **Phase 2 & 2.1** | Telemetry contracts, SQLAlchemy 2.0 + PostgreSQL 16, 10 ORM models, Alembic `0001` & `0002_integrity_hardening`, preflight test, 10 repositories, live DB health | **Complete & committed** (`b2a0b07`, pushed; `0002` NOT applied to `platform_internal`) |
| **Phase 3A** | Inbound telemetry ingestion API (`POST /api/v1/telemetry/events`), single/batch atomic persistence, streaming byte-limit guard, ownership & idempotency checks, 9 integration tests | **Complete & committed** (`53028b1`) |
| **Phase 3B** | Target A Shop API (`:8001`), Target A PostgreSQL (`:5433`), contract-compatible telemetry generator (6 types), isolated failure injector (`:8090`), DB exhaustion & recovery scenario, 5 simulator tests | **Complete & verified — uncommitted** (`5/5` simulator tests + `39/39` backend tests passed; all 6 Docker services `healthy`) |
| Phase 3C | Read-only Target A adapters, fixed bridge, bounded collector | **Implemented; runtime verification pending** |
| Phase 4A | Detection and classification, evidence, condition-specific lifecycle | Implemented; 19 focused tests and full backend suite passed on isolated databases. Development deployment pending. |
| Phase 4B / 4C | Investigation, root cause analysis, reports and recommendations | Not started |
| Phase 5 | LangGraph investigation workflow, deterministic confidence engine, abstention, optional LLM explanation | Not started |
| Phase 6 | Full React dashboard (timeline replay, Cytoscape.js graph, report, evidence, read-only audit proof) | Not started |
| Phase 7 | Full evaluation (real runs only) + optional Level 2 advisory/approval package after explicit approval | Not started |

## Implemented vs. Planned vs. Outstanding

| Capability | Status | Evidence / Notes |
| :--- | :--- | :--- |
| Universal Pydantic v2 telemetry contracts (6 types) | Implemented & verified | `app/models/telemetry.py`; 14 tests in `test_telemetry_contracts.py` passed |
| SQLAlchemy 2.0 engine, session lifecycle, safe `SELECT 1` probe | Implemented & verified | `app/db/base.py`, `app/db/session.py`; live `database_status: "connected"` |
| 10 PostgreSQL ORM models + Phase 2.1 cross-record integrity | Implemented & verified | `app/db/models.py`; composite UQs/FKs, CHECK constraints |
| Alembic migration `0001_initial_schema` | Applied to `platform_internal` | `alembic_version` = `0001_initial_schema` |
| Alembic migration `0002_integrity_hardening` | Verified on disposable DBs | **NOT applied** to `platform_internal` |
| Inbound telemetry ingestion API (`POST /api/v1/telemetry/events`) | Implemented & verified | `app/api/telemetry.py`; 9 tests in `test_telemetry_ingestion.py` passed (including streaming byte limit) |
| Target A Shop API + PostgreSQL (`:8001` / `:5433`) | Implemented & verified (uncommitted) | `simulators/shop-api/`, `simulators/database/init.sql`; 5 tests passed |
| Isolated failure injector (`:8090`, DB connection exhaustion) | Implemented & verified (uncommitted) | `failure-injector/`; live start/degraded/stop/healthy cycle verified |
| Read-only Target A adapters and bounded collector | Implemented; runtime verification pending | Six fixed GET-only adapters, bridge, bounded collector, and tests added |
| Detection and classification | Implemented and verified | `app/detection/engine.py`, incident API and 19 focused tests |
| NetworkX graph, LangGraph workflow, confidence engine | Pending | Investigation and later phases |
| Optional LLM provider (Ollama / Azure OpenAI) | Not implemented (Phase 5) | Config fields exist; default `LLM_PROVIDER=none`; Ollama not installed locally |

## Verification & Git Summary

### Phase 4A final hardening verification (2026-12-21)

- Focused suite on `platform_test_phase4a_0002`, revision `0002_integrity_hardening`: **19 passed, 1 warning in 38.49s**.
- Full backend suite with explicitly named isolated test databases: **69 passed, 1 skipped, 1 warning in 45.23s**. The opt-in Phase 3D live test was skipped because it invokes the external simulator injector. The warning is the existing Starlette/httpx deprecation.
- Verified high versus critical thresholds, same-metric reuse beyond one hour, escalation, independent metrics, metric-specific recovery, recurring incidents, historical preservation, old log suppression, concurrent detection, target/service isolation, evidence identity, newest-5,000 selection, and insufficient telemetry handling.
- Read-only migration preflight of `platform_internal` at `0001_initial_schema`: all nine checks returned zero violations. Health telemetry inspection found 800 total, 800 missing normalized `health_status`, and zero invalid non-null values. Migration `0002` does not reconstruct those lost fields.
- Read-only Docker inspection found all eight running containers healthy. Backend and collector attach only to `platform_internal`; the bridge alone attaches to both platform and target networks. Post-suite database revision checks confirmed both development `0001` and isolated Phase 4A `0002`.
- Deployment gate: explicit approval to migrate `platform_internal`, deploy updated backend, and collect fresh normalized health telemetry. Detection policies and limitations are in README and ARCHITECTURE. Phase 4B/4C remain pending.

### Phase 3D gap-closure verification (2026-12-21)

- Live automated E2E test passed: normal -> externally initiated connection exhaustion -> recovery, with six telemetry kinds and distinguishable error/change evidence persisted through the bridge, collector, and Phase 3A ingestion path.
- Bridge and collector destinations are fixed and fail closed; adapter reads are streamed with a 512 KiB ceiling. Collection records internal `target_read_*` audit entries and the collector has a process healthcheck.
- Actual container DNS checks confirmed backend and collector cannot resolve Target A PostgreSQL or failure-injector; only the bridge is dual-homed. Alembic remains `0001_initial_schema`.

### Phase 3C verification update (2026-12-21)

- Ephemeral Docker backend test container: **45 passed, 1 warning** (adapter allowlist/GET-only behavior, timeout and response bounds, contracts, atomic ingestion, duplicate handling, and collection).
- Target A simulator/failure-injector suite: **5 passed, 1 warning**. Frontend container: TypeScript check passed, Vitest **2 passed**, and production build passed.
- Live normal -> connection exhaustion -> recovery collection succeeded; backend/collector are platform-only and the bridge is the sole dual-network service. `platform_internal` remains at Alembic `0001_initial_schema`.

- **Git commits:** `2cb5422` (Phase 1), `32edc51` (Vitest), `242d93e` (Frontend rebuild docs), `b2a0b07` (Phase 2), `53028b1` (Phase 3A). Phase 3B changes are **uncommitted**.
- **Backend tests:** `.\.venv\Scripts\python.exe -m pytest` (in `backend/`) → **`39 passed, 0 failed, 0 skipped, 1 warning in 7.13s`**
- **Target A simulator tests:** `.\.venv\Scripts\python.exe -m pytest simulators/shop-api/tests/test_shop_api.py` → **`5 passed, 0 failed, 0 skipped, 1 warning in 1.93s`**
- **Docker Compose stack (`docker compose ps`):** all **6** containers running and **`healthy`**:
  - `platform_internal` network: `platform-postgres` (`:5432`, `0001_initial_schema`), `platform-backend` (`:8000`), `platform-frontend` (`:5173`)
  - `target_a_net` network: `target-a-postgres` (`:5433`), `target-a-shop-api` (`:8001`), `target-a-failure-injector` (`:8090`)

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
