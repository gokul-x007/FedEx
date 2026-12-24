# Development Log

## Phase 6B submission readiness review

- Found unauthenticated API/record-only review endpoints and all-interface live demo port bindings. Compose source now defaults published ports to loopback, with explicit bind overrides; this does not add authentication and the running containers were not recreated. No external target-write capability was added.
- Replaced detection worker PID-only health with a local atomic progress marker and a stale/failure-aware Docker probe. Added bounded streamed telemetry bridge reads, a 12-second frontend GET timeout, and PEM/key exclusions from the Docker build context. No new dependencies, migrations or backend scoring changes.
- Focused worker/bridge tests **15 passed**, including the health-command regression added after the broader run. Non-destructive backend regression **100 passed, 2 skipped**, plus one standalone schema-isolation test passed; database and ingestion modules whose fixtures drop/recreate databases were excluded except that standalone test. Frontend TypeScript passed, **29 tests passed**, production build passed. Compose config validated with loopback bindings. Nine existing containers healthy; live bindings still all-interface. Fixture GETs showed diagnosed/approved and inconclusive/rejected records, both with unverified reviewer and no remediation. Browser host unavailable. No live mutation, fault injection or provider request.

## Phase 6A automatic detection integration

- Confirmed the previous collector only ingested telemetry and detection required the manual POST. Added an internal-network-only scheduled worker using the existing detector, transaction-scoped advisory lock and bounded telemetry selection. Per-target fingerprints avoid unchanged scans; failures roll back without marking work complete, and startup rescans after restart. Updated phase and OpenAPI metadata, Compose configuration and example settings. No schema or target-access change.
- Corrected opt-in simulator test input to `hold_connections` and changed its incident check to allow the automatic worker to win the creation race. The simulator tests were not executed. Isolated worker tests cover creation, evidence, recovery, duplicate prevention, concurrency with manual detection, failure rollback/retry, one-cycle scheduling, shutdown, batching and skipping irrelevant events; explicit investigation, report and record-only review were verified with deterministic provider fallback.
- Backend regression: **110 passed, 2 skipped, 1 deselected, 1 warning in 82.10s**. The excluded test downgrades the database schema to base, prohibited by this task; the two skips are opt-in live simulator tests. The disposable test databases used by remaining fixtures were verified absent before creation. Frontend TypeScript passed, **27 tests passed**, production build passed. Compose configuration validated; eight existing containers healthy, network isolation checked, and `platform_internal` remained at `0002_integrity_hardening`. Existing backend health returned phase 3 because the new source was not deployed. No live injection, mutation request or provider call was made.

## Phase 5E readability and reliability

- Increased meaningful content, reference, review and form typography; improved contrast, wrapping and mobile stacking. Added paginated investigation telemetry browsing, GET-only retry for failed incident/investigation/report reads, and an explicit successful-reload requirement before resubmitting an uncertain review. Preserved prior Phase 5D work and all backend behavior.
- `npx.cmd tsc --noEmit` passed; `npm.cmd test -- --maxWorkers=1` passed **27 tests**; `npm.cmd run build` passed. GET-only live checks returned health `ok`, database `connected`, and 404 timeline records for each existing diagnosed/approved and inconclusive/rejected fixture. No live mutation or provider calls. Browser automation unavailable; 100% zoom, keyboard and responsive visual checks remain manual. No deployment performed.

## Phase 5D product redesign

- Reorganized incident detail into mounted overview, investigation and report/review sections, with focused subnavigation for assessment, hypotheses, evidence, summary and recommendations. Added an overview workflow introduction and severity counts derived from returned incidents; redesigned light palette, typography, hierarchy and responsive styling. Existing monitoring, investigation, report and record-only review flows remain intact; no dependencies, backend changes or migrations.
- TypeScript passed; frontend tests **22 passed**; production build passed. Local Vite proxy returned HTTP 200, API `ok`, database `connected`, and both closed diagnosed/approved and inconclusive/rejected fixtures through GET only. No live writes or provider calls. Browser automation was unavailable, so desktop/tablet/mobile visual, keyboard and overflow checks were not performed. Redesign was not deployed in this session.

## Phase 5C reporting and review frontend

- Added report retrieval and explicit generation, version/snapshot selection, report evidence and recommendation packages, and confirmed approval/rejection with duplicate prevention and 409 state reload. New investigation completion refreshes report prerequisites. Reviewer identity is unverified; no operation executes remediation. No new dependencies, backend changes or migrations.
- `npx.cmd tsc --noEmit` passed, `npm.cmd test` passed 18 tests, and `npm.cmd run build` passed. Live GET-only detail and recommendation checks returned version 1 diagnosed/0.70/approved and inconclusive/0.00/rejected fixtures; both showed identity unverified and remediation not executed. No live mutation or provider calls. Browser automation unavailable; no frontend deployment performed here.

## Phase 5B investigation workspace

- Added investigation snapshot retrieval, user-initiated start/refresh, history selection, stage visualization, deterministic diagnosis, ranked hypotheses, evidence IDs, telemetry filtering, causal and dependency observations, recovery, and provider transparency. Added Clear filters to the incident register. No new dependencies, backend changes, database migrations or target operations.
- `npx.cmd tsc --noEmit` and `npm.cmd run build` passed; `npm.cmd test` passed 10 tests. Read-only live GET verification returned the diagnosed 0.70 fallback snapshot with 3 history entries and the inconclusive 0.00/leading 0.55 validated-advisory snapshot with 1 history entry. Each contained 404 timeline entries. No live POST or LLM call was performed. Browser automation host was unavailable.

## Phase 5A frontend monitoring

- Replaced the Phase 1 placeholder with a light monitoring shell, real API health and incident summaries, search/filter/sort, detail navigation, responsive styles and accessible loading/error/empty states. Polling uses GET-only requests and abort/timer cleanup. No new libraries, backend changes, migrations or target operations.
- `npx.cmd tsc --noEmit` passed; `npm.cmd test` passed 4 tests; `npm.cmd run build` passed. Vite proxy verified platform health `ok`, database `connected`, 6 incidents and matching incident detail. Browser automation was unavailable, so visual viewport verification remains outstanding. Docker CLI was unavailable in this shell; no container changes were made.

## 2026-12-22 — Phase 4C reports and record-only approval

- Added deterministic, evidence-validated, versioned reports using existing Report fields and repositories. Recommendation IDs are stable within a snapshot, decisions are bound to report and recommendation, repeated generation and identical decisions are idempotent, and conflicting decisions are rejected. An incident-scoped PostgreSQL advisory lock serializes competing operations. No target execution or new provider call was added.
- Fixed the Phase 4B provider limitation so it appears only for deterministic fallback. Updated `.env.example` with the provided Gemini and Groq models, 15-second timeout, 1,024 output token cap, 10 request daily budget and 40,000 reserved-token budget. The safe example provider remains `none`.
- Focused Phase 4C run including the concurrency regression: **8 passed, 1 warning in 3.23s**. Complete backend after all code changes: **104 passed, 2 skipped, 1 warning in 48.33s**. The skipped tests are opt-in simulator tests. Eight existing containers were healthy; backend and collector remained platform-only and bridge dual-homed. Running containers were not rebuilt in this task.
- User-provided prior results: Gemini live adapter, Groq live adapter and Gemini end-to-end investigation passed; inconclusive remained inconclusive; capacity and availability confidence were 0.55 and 0.20; normal and explicit-refresh snapshot reuse passed; one history snapshot, one provider attempt, 5,120 reserved units and 34,880 remaining. These cloud checks were not independently repeated. Groq live end-to-end and live budget exhaustion were not verified.

## 2026-12-22 — Phase 4B completion and recovery verification

- Confirmed overnight runtime state. Health incident `59c1df2f-a2dc-4c0e-bc93-fb311086e0e1` and metric incident `054a3540-8f55-4ace-8141-1565eef5f692` are closed. The metric closed at `2026-12-21T13:29:03.495918Z` after fresh normal samples. Their pre-investigation detection evidence was retained.
- Added final nearest-observation and five-minute dependency-corroboration checks, structured confidence components, and bounded post-recovery health observations. The 0.70 threshold remains unchanged. Added regression tests for distant dependency observations and concurrent requests sharing one provider call. `phase4b-evidence-v4` fingerprints permit a single updated snapshot.
- Focused investigation/provider/collection tests: **37 passed, 1 warning in 6.01s**. Complete backend: **96 passed, 2 skipped, 1 warning in 66.73s**. Skips are opt-in simulator tests; warning is the existing Starlette/httpx deprecation. An earlier opt-in live test passed **1 test in 53.73s** before the final nearest-observation refinement; no new failure was injected during the 2026-12-22 continuation.
- Rebuilt and restarted backend and collector with final source. All eight services healthy; backend and collector remained platform-only and could not resolve the target database or failure-injector hostnames. The bridge remained dual-homed. `platform_internal` is `0002_integrity_hardening`.
- Refreshed the recovered health incident using deployed source. Snapshot `5d5a977b-dcf9-4b97-81ed-1a63f3d366f2` diagnosed connection capacity pressure at 0.70, with 34 supporting evidence IDs, no contradictions, and a 0.35 availability alternative. Dependency observation `011fc055-71f9-4249-aa96-0ef6eee7dac8` was observed at `13:28:04.401415Z`. Causal telemetry `f7530ca5-793b-4b77-a1de-80c7428bff93` records observed database utilization; `d05f925b-ae1f-4897-9cea-9cbb0de97150` records an API acquisition error associated by inference. A repeated refresh reused the same snapshot. Twenty bounded healthy recovery observations were present.
- Gemini and Groq are unconfigured; no live cloud request was made. Their structured response and fallback paths were mocked. Request and conservative token reservation budgets are stored in internal audit events and persist across process restarts; usage resets by UTC day. Provider prose is discarded and cannot override deterministic diagnosis. The reservation is not a provider billing guarantee.

## 2026-12-21 — Phase 4B final integration

- Dependency collection now records bounded genuine observations in internal audit rows at most once per edge per UTC minute, serialized by advisory lock. Existing edge first-observed timestamps are preserved. Investigations select up to 500 observations within the incident window and link them to up to 100 same-target adjacent edges. Observations are not backdated or treated as continuous presence.
- Added optional fixed-endpoint Groq adapter. Configure `LLM_PROVIDER=groq`, `GROQ_API_KEY`, `GROQ_MODEL`, optional `GROQ_TIMEOUT_SECONDS` (default 5, max 15), and `GROQ_MAX_TOKENS` (default 512, max 1024). Inputs contain candidate categories and evidence IDs, not raw logs. Structured categories/IDs are validated; provider prose remains untrusted advisory and cannot alter deterministic status or scores. Missing credentials, timeout, rate limiting and malformed responses fall back. Mocked tests passed; live Groq remains unverified because credentials and model are not configured.
- Focused investigation/provider/collection: **26 passed, 1 warning in 5.32s**. Full backend: **85 passed, 2 skipped, 1 warning in 49.96s**. The skips are opt-in simulator tests and the warning is the existing Starlette/httpx deprecation.
- Opt-in local test `test_phase4a_live_detection_and_recovery`: final retry **1 passed in 61.04s**. First attempt failed because pooled product requests did not produce 503; second attempt's healthy baseline found a metric incident from that first run. Fresh normal metric samples closed it. The final retry produced health incident `68745071-0731-4e77-a908-c10605e1de6f` (high) and metric incident `4c4dbbc8-d9b1-40c3-a673-0933281d70c7` (critical). Run `4e0c4783-11aa-4dc7-995f-7ce0220a84f7` was inconclusive, deterministic fallback, capacity and availability hypotheses each 0.35, 24 and 15 supporting evidence IDs respectively, no contradictory evidence and an empty causal chain. Capacity-specific log evidence was missing. The health incident closed after fresh health recovery; the metric incident closed after additional normal read samples. Both retain evidence. All eight containers healthy and network isolation confirmed.

## 2026-12-21 — Target A Phase 4B integration

- Added shared validated connection-capacity interpretation for Target A's `pg_active_connections`/`max_connections` (database-wide) and the prior `pg_connections_active`/`pool_max` (application pool), retaining source telemetry unchanged. Detection and investigation use the shared interpreter. Generic connection-acquisition errors and failed traces support availability but do not by themselves prove capacity exhaustion.
- Added fixed GET-only dependency forwarding and bounded validation. The collector validates target and registered service ownership/name, then atomically inserts first-observed directed edges with simulator-configuration provenance. Duplicate polls retain the original timestamp. No historical timestamp is invented. The existing unique edge schema cannot preserve repeated observation timestamps, so a still-valid edge may fall outside a later investigation window.
- Focused collection/detection/investigation: **41 passed, 1 warning in 43.54s**. Full backend after rule-version fingerprint change: **80 passed, 2 skipped, 1 warning in 43.51s**. Skips are opt-in live tests; the warning is Starlette/httpx deprecation.
- Rebuilt backend, collector and bridge. All eight containers healthy; backend/collector platform-only and bridge dual-homed. Fresh edge `22222222-2222-4222-8222-222222222222` → `33333333-3333-4333-8333-333333333333` observed at `2026-12-21T12:53:01.145816Z`, provenance `simulator_configuration`; repeat polls retained one edge. Fresh `pg_active_connections` 2 connections, `max_connections` 20 at `12:53:07.053692Z`, interpreted as database scope.
- Reinvestigation run `c4d00f0a-14f4-4ac3-8526-6a8375504611` for the earlier recovered incident remained inconclusive. The new edge postdates its window and no capacity-specific error establishes exhaustion. No failure injector was accessed. Development database remains `0002_integrity_hardening`.

## 2026-12-21 — Phase 4B evidence hardening

- Read-only development telemetry inspection found 8 `shop_db_error` logs, 16 request traces, 10 `pg_active_connections` samples, 16 `db_connection_errors_total` samples, and no dependency edges for the target in the selected window. The database-service metric carries `max_connections`, whereas the MVP evaluator currently recognizes `pg_connections_active` with `pool_max`. API-service error logs describe connection acquisition failure but do not match the capacity-specific pattern. Service scoping excludes the database-service observations in the absence of a persisted edge. No ground-truth labels were inspected.
- Added up to 100 observations per telemetry type, proximity ordering, time-windowed dependency scoping, dependency-backed cross-service correlation, structured observed and inferred chain steps with telemetry IDs, and explicit fingerprint-deduplicated reinvestigation snapshots. Prior audit snapshots and hypotheses remain intact. Historical metric/incident context remains bounded.
- Reinvestigated `c69ce881-1f5f-458e-8c88-354b38ed7047` in the internal database using the updated engine. Run `a63d652f-3562-4e07-93e8-65d6db37062d` remained inconclusive: availability hypothesis 0.35 with three health evidence references, independent causal evidence and dependency links missing, and an empty causal chain. Timeline contained 32 metrics, 16 logs, 16 traces, and 100 health events. Incident remained closed. Existing development backend was not redeployed.
- Final source verification: focused investigation suite **6 passed, 1 warning in 5.87s**; complete backend **75 passed, 2 skipped, 1 warning in 47.39s**. Skips are opt-in live simulator tests; warning is the existing Starlette/httpx deprecation.

## 2026-12-21 — Phase 4B investigation

- Added bounded internal telemetry investigation with explicit audited stages, target/service scoping, timeline, adjacent dependency context, deterministic competing hypotheses and source-linked evidence. Per-incident PostgreSQL advisory locks and persisted audit snapshots make repeat requests idempotent. Existing incident statuses remain unchanged.
- Added POST/GET investigation endpoints. Confidence uses an MVP heuristic and abstains when the evidence is insufficient. A provider protocol exists but no LLM provider implementation is configured; deterministic fallback is the active path.
- Focused tests: **3 passed, 1 warning in 2.24s** after the final service-isolation adjustment. Complete backend before that adjustment: **72 passed, 2 skipped, 1 warning in 48.80s**. The skipped tests require the opt-in live simulator harness; warning is the existing Starlette/httpx deprecation.
- Investigated recovered development incident `c69ce881-1f5f-458e-8c88-354b38ed7047` directly against the internal database. The snapshot was inconclusive, with an availability hypothesis at 0.35, three supporting health evidence IDs, and independent causal evidence missing. No external target was accessed and no migration was applied.

## 2026-12-21 — Phase 4A live integration verification

- Extended the opt-in Phase 3D harness with `test_phase4a_live_detection_and_recovery`. The host-side harness alone invoked the existing isolated simulator exhaustion control and always released it in `finally`.
- `python -m pytest tests/test_phase3d_e2e.py::test_phase4a_live_detection_and_recovery -v -s` with `PHASE3D_E2E=1` and the internal database URL: **1 passed in 45.22s**.
- Baseline detection created no incidents. During simulated degradation, fresh abnormal service-health telemetry was persisted and detection created incident `c69ce881-1f5f-458e-8c88-354b38ed7047`, category `service_health`, severity `high`, with four evidence rows linked to actual telemetry. List/detail agreed; repeated detection created no duplicate.
- Following simulator release, two fresh healthy records were observed and detection closed the same incident. All four evidence rows remained. All eight containers were healthy, the backend reported connected, and network inspection confirmed backend/collector platform-only and bridge dual-homed. Internal revision remained `0002_integrity_hardening`.
- This run verified the degraded health rule; it did not independently establish live sustained metric or critical-severity behavior. Unit/integration tests cover those rules.

## 2026-12-21 — Phase 4A development deployment

- Stopped backend and collector and verified no remaining internal database sessions. Created PostgreSQL 16 custom backup at `C:\Users\gokul\NexoraBackups\platform_internal_20261221_pre0002.dump` (archive timestamp 2026-12-21 12:23:15 UTC, 579474 bytes, SHA-256 `4080b4a440b66cdb771f9ef11bc9e9dffbba76ed3c3b62791f2db32de1819927`). The copied file hash matched the container archive; `pg_restore -l` listed all ten platform tables and Alembic version, and `pg_restore -f /dev/null` read the archive successfully.
- Read-only repeat of the nine migration preflight checks found zero violations. Applied only existing `0002_integrity_hardening` to `platform_internal`. Alembic current is `0002_integrity_hardening`; `alembic check` reported no new upgrade operations. Two non-null target columns, 11 composite consistency foreign keys, two indexes and all 830 pre-migration health records were present after migration.
- Rebuilt and restarted backend and collector. All eight services healthy; backend and collector remain platform-network only and bridge remains dual-homed. API health returned `ok` and `connected`. Fresh telemetry inspection showed 11 normalized health events and 830 legacy events without status at the time of the check.
- Two live detection calls returned zero findings, zero incident creations and zero evidence additions; the list was empty. Live abnormal classification, detail, evidence and recovery verification remain pending naturally occurring telemetry. No failure injection was initiated.
- Restore procedure, only when explicitly authorized and after isolating writers: verify the target and backup, copy the archive into the PostgreSQL container, and use `pg_restore` against a separately created empty recovery database. Compare its data before any separately approved replacement of the development database. Do not restore over a populated database without an approved recovery plan.

## 2026-12-21 — Phase 4A final hardening

- Fixed sustained metric severity using explicit MVP high/critical threshold pairs (connections 90%/95% of pool capacity; error ratios 0.05/0.10). Critical classification is preserved while an incident is ongoing.
- Removed the one-hour active-incident expiry; added metric-specific recovery after three below-threshold samples within five minutes, health recovery before new finding persistence, historical replay suppression and exclusion of old connection logs after healthy observations. Continued using internal telemetry only, transaction advisory locking, independent metric keys and persisted evidence references.
- Expanded focused regression coverage to 19 tests, including severity, metric reuse over two hours, recovery and recurrence, old error replay, concurrent detection and target/service isolation. Added database identity guards to disposable Phase 2 and Phase 3A test fixtures.
- `python -m pytest tests/test_incident_detection.py -q`: **19 passed, 1 warning in 38.49s**. Full backend `python -m pytest -q`: **69 passed, 1 skipped, 1 warning in 45.23s**. The live injector test remained opt-in/skipped. Both runs used isolated PostgreSQL databases; warnings are the existing Starlette/httpx deprecation.
- Read-only counts for all nine migration `0002` preflight predicates on `platform_internal`: zero violations each. Development revision `0001_initial_schema`. At inspection, 800 of 800 service-health events lacked normalized status. No migration or development data backfill was performed.
- Read-only post-suite verification confirmed `platform_internal` at `0001_initial_schema` and `platform_test_phase4a_0002` at `0002_integrity_hardening`. Docker reported eight healthy containers; backend and collector were platform-only, and the bridge was dual-homed.
- Remaining deployment steps: explicit `0002` migration approval and fresh normalized telemetry after backend deployment. MVP limitations include bounded latest 5,000 events, no inferred recovery for standalone log incidents or unspecified metric identities, and no root-cause investigation.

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

## 2026-12-19 — Phase 2 Implementation: Contracts & Database Foundation

Implemented Phase 2 strictly inside `C:\FedEx\incident-platform\` (no commits, no pushes, no Phase 3 features):

### Dependencies Added (`backend/pyproject.toml`)
- `sqlalchemy>=2.0.36,<2.1.0` (installed `2.0.59`)
- `alembic>=1.14.0,<2.0.0` (installed `1.20.1`)
- `psycopg[binary]>=3.2.3,<4.0.0` (installed `3.3.10`)

### Modules Created / Updated
- **Telemetry contracts:** `backend/app/models/telemetry.py`, `backend/app/models/__init__.py`
  - Discriminated union covering `metric`, `log`, `trace`, `heartbeat`, `service_health`, `change`.
  - Rejects naive timestamps (normalizes aware timestamps to UTC), non-numeric/non-finite metric values (`bool`, strings, `NaN`, `Inf`), blank required fields, and explicit secret keys in labels/payloads.
- **Database engine & session lifecycle:** `backend/app/db/base.py`, `backend/app/db/session.py`
  - SQLAlchemy 2.0 `DeclarativeBase` with deterministic constraint/index naming convention + `TimestampMixin`.
  - Pooled engine reading `Settings.database_url.get_secret_value()` with `pool_pre_ping=True` and `connect_timeout=5`.
  - `check_database_connectivity()` executes minimal read-only `SELECT 1`, returning `connected` | `not_configured` | `unavailable`, logging only exception class names (never credentials/DSNs).
- **ORM models (10 tables):** `backend/app/db/models.py`
  - `targets`, `services`, `telemetry_events`, `dependency_edges`, `incidents`, `hypotheses`, `evidence`, `reports`, `audit_events`, `approval_decisions`.
  - UUID primary keys, explicit FKs and `ondelete` policies (`CASCADE`, `SET NULL`, `RESTRICT`), CHECK/UNIQUE constraints, composite indexes, JSONB only for semi-structured fields, zero ground-truth label columns.
- **Repository layer:** `backend/app/db/repositories.py`, `backend/app/db/__init__.py`
  - 10 parameterized repositories with explicit missing-record handling (`None` on `get_*`, `RecordNotFoundError` on missing update/delete), zero arbitrary SQL execution, zero target-system mutations, zero ground-truth accessors.
- **Alembic:** `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_initial_schema_initial_phase_2_schema.py`.
  - Updated `docker/backend.Dockerfile` to copy `alembic.ini` and `alembic/`.
  - Added `path_separator = os` in `alembic.ini` to eliminate Alembic 1.20 deprecation warnings.
- **Health endpoint:** `backend/app/main.py`
  - Added `lifespan` engine disposal and live `database_status` reporting (`status: "degraded"` when `database_status == "unavailable"`). Preserved `platform: "the platform"`.
- **Tests:** updated `backend/tests/test_health.py`; created `backend/tests/test_telemetry_contracts.py` and `backend/tests/test_database_and_models.py`.

### Verification Results
- **Alembic cycle (`localhost:5432/platform_internal`):**
  - `alembic revision --autogenerate -m "initial phase 2 schema" --rev-id 0001_initial_schema` → **exit 0** (detected all 10 tables)
  - `alembic upgrade head` → **exit 0**
  - `alembic current` → `0001_initial_schema (head)`
  - `alembic downgrade base` → **exit 0**
  - `alembic upgrade head` → **exit 0**
- **Backend pytest (`.\.venv\Scripts\python.exe -m pytest`):** → **26 passed, 4 warnings in 6.59s** (isolated `platform_test_phase2` DB created/migrated/tested/dropped cleanly).
  - Warnings: 1 `StarletteDeprecationWarning` (`httpx` vs `httpx2`) + 3 Alembic `path_separator` warnings (subsequently fixed in `alembic.ini`).
- **Frontend regression (`frontend/`):**
  - `npx.cmd tsc --noEmit` → **exit 0**
  - `npm.cmd run build` → **exit 0** (`vite v6.4.6`, `1.42s`)
  - `npm.cmd test` → **2 passed** (`vitest v5.1.2`, `1.70s`)
- **Backend Docker rebuild (only `backend` rebuilt; `postgres` and `frontend` untouched):**
  - `docker compose build backend` → **exit 0**
  - `docker compose up -d --no-deps backend` → **exit 0**
  - `docker compose ps` → all 3 containers **`healthy`**
  - `docker exec platform-backend alembic current` → `0001_initial_schema (head)` (no deprecation warnings)
  - `docker exec platform-backend alembic check` → `No new upgrade operations detected.`
  - `docker exec platform-postgres psql -U platform_dev -d platform_internal -c "\dt"` → all 10 tables + `alembic_version` (11 rows)
- **Live HTTP probes:**
  - `GET http://localhost:8000/api/v1/health` → **HTTP 200**, `{"status":"ok","platform":"the platform","phase":2,"request_id":"666965c4-8c37-419f-9db7-263022a2af38","llm_provider":"none","database_status":"connected"}`
  - `GET http://localhost:5173/` → **HTTP 200**, `<title>the platform</title>`
  - `GET http://localhost:5173/api/v1/health` → **HTTP 200**, `{"status":"ok","platform":"the platform","phase":2,"request_id":"89bf68d7-e004-4be4-b262-0036c5adb1de","llm_provider":"none","database_status":"connected"}`
- **Backend logs:** Zero errors, zero credential leakage (`public_summary` only).

### Product Naming Note
Phase 2 prompt header referenced `NEXORA`, whereas the original project brief instructed using `"the platform"` until explicitly requested to name it. Preserved `"the platform"` in code/API/UI pending explicit user confirmation.

---

## 2026-12-19 — Phase 2.1 Integrity Hardening (Recorded from Repository State)

Phase 2.1 changes exist in the working tree (uncommitted and unpushed):

- **`backend/alembic/versions/0002_integrity_hardening_phase_2_1.py`:** `down_revision = "0001_initial_schema"`.
  - Adds `_assert_no_legacy_inconsistencies()` DO-block preflight across 9 cross-record/window invariants before DDL runs.
  - Adds and backfills non-null indexed `target_id` on `hypotheses` and `evidence`.
  - Adds 6 composite unique constraints, 11 composite cross-record FKs (including column-scoped `ON DELETE SET NULL (<col>)`), `CHECK valid_window` on `incidents`, `CHECK incident_requires_target` on `audit_events`, and full `downgrade()`.
- **`backend/app/db/models.py`:** Updated with composite constraints, denormalized `target_id` columns, explicit `foreign_keys=...`, and `passive_deletes=True` on relationships.
- **`backend/app/db/repositories.py`:** Added `RelationshipIntegrityError`, `_require_incident()`, `_require_service_for_target()`, and cross-record / time-window validation across repository methods.
- **`backend/tests/test_health.py`:** Explicitly passes `database_url=None` in non-DB health/CORS tests for isolation.
- **`backend/tests/test_database_and_models.py`:** Expanded from 5 to 8 tests (added `test_repository_rejects_cross_record_relationships`, `test_database_constraints_reject_cross_record_relationships`, and `test_integrity_constraints_preserve_optional_delete_semantics`).
- **Previously verified Docker run (reported):** **29 passed, 1 external deprecation warning** (`StarletteDeprecationWarning`), with migration `upgrade → downgrade → upgrade` passing against disposable database `platform_test_phase2`.
- **Not yet done in Phase 2.1:** migration `0002` has **not** been applied to `platform_internal`; `platform-backend` container image has **not** been rebuilt with `0002`; no regression test yet verifies `_assert_no_legacy_inconsistencies()` preserves legacy rows on abort; `RelationshipIntegrityError` is not yet re-exported in `app/db/__init__.py`.

---

## 2026-12-19 — Read-Only Inspection & Documentation / Ignore Cleanup

### Read-Only Inspection Findings
- **Git commits pushed to `origin/main`:** Confirmed via `git ls-remote --heads origin` that `2cb5422`, `32edc51`, and `242d93e` (all three Phase 1 commits) are pushed to `https://github.com/gokul-x007/FedEx.git`. (Earlier docs incorrectly described Phase 1 commits as unpushed and omitted `242d93e`.)
- **Database name clarification:** PostgreSQL owner/role is `platform_dev`; actual database name is `platform_internal` (`postgres`, `template0`, `template1` also exist). No database named `platform_dev` exists.
- **Migration state verified read-only:**
  - Host `alembic heads` → `0002_integrity_hardening (head)`.
  - `platform_internal.alembic_version` → `0001_initial_schema`.
  - Running `platform-backend` container `/app/backend/alembic/versions` → contains `0001_initial_schema_initial_phase_2_schema.py` only (`alembic heads` → `0001_initial_schema (head)`).
- **Test collection verified read-only:** `pytest --collect-only -q` collected **29 tests** (`8` DB + `7` health + `14` telemetry); tests were not executed during inspection or cleanup.
- **Generated build dir:** `backend/build/` exists (19 files under `backend/build/lib/app/...`), previously unignored in both `.gitignore` and `.dockerignore`.
- **Phase 3 boundary verified:** All Phase 3+ backend packages contain only 0-byte `__init__.py` files; `simulators/*`, `failure-injector/`, `docs/` contain only `.gitkeep`.

### Cleanup Changes Applied (Docs & Ignore Rules Only)
- **`.gitignore`:** Added `backend/build/` (`backend/build/` **preserved on disk, not deleted**).
- **`.dockerignore`:** Added `backend/build` to exclude it from Docker build context.
- **Documentation updated:** `README.md`, `ARCHITECTURE.md`, `DEVELOPMENT_LOG.md`, `HANDOVER.md`, `PROJECT_STATUS.md` reconciled with actual Phase 2.1, migration `0002`, 29-test, pushed-commit, and live container/DB state.
- **Strict boundaries honored:** No application code, models, migrations, or tests modified; no migrations applied; no containers rebuilt or restarted; no `git add`/`commit`/`push`/`reset`/`clean` executed; Phase 3 not started.

---

## 2026-12-19 — Phase 2 Closure: Migration 0002 Preflight Regression Test

Added `test_migration_0002_preflight_aborts_and_preserves_legacy_data` to `backend/tests/test_database_and_models.py` (no application code, models, or migrations modified):

- Uses a separate disposable PostgreSQL database (`platform_test_phase2_preflight`) with explicit guard asserting it is never `platform_internal`, `postgres`, `template0`, or `template1`.
- Upgrades disposable DB to `0001_initial_schema`, inserts a deliberate cross-target `telemetry_events.service_id` mismatch (valid in `0001`, rejected by `0002` preflight), attempts `command.upgrade(..., "0002_integrity_hardening")`, asserts abort message (`"telemetry event service target mismatch"`), verifies `alembic_version` remains `0001_initial_schema`, confirms legacy row values are unchanged, confirms `hypotheses.target_id` / `evidence.target_id` were not created, and drops the disposable DB in `finally`.
- **Full backend test suite executed:** `.\.venv\Scripts\python.exe -m pytest` (in `backend/`)
  - Result: **`30 passed, 0 failed, 0 skipped, 1 warning in 8.50s`**
  - Breakdown: `9` in `test_database_and_models.py`, `7` in `test_health.py`, `14` in `test_telemetry_contracts.py`
  - Warning: `StarletteDeprecationWarning` (`httpx` vs `httpx2`, external, non-blocking).
- **Database safety confirmed:** `platform_internal` untouched at `0001_initial_schema`; both disposable DBs (`platform_test_phase2`, `platform_test_phase2_preflight`) dropped cleanly.
- **Git & phase boundaries honored:** Nothing staged, committed, or pushed; Phase 3 not started.

---

## 2026-12-21 — Phase 2 Final Verification & Backend Container Rebuild

Completed full Phase 2 & Phase 2.1 verification:

- **Backend pytest (`.\.venv\Scripts\python.exe -m pytest`):** → **`30 passed, 0 failed, 0 skipped, 1 warning in 12.33s`** against disposable databases `platform_test_phase2` and `platform_test_phase2_preflight`.
- **Frontend verification:**
  - Windows host: `npx.cmd tsc --noEmit` → **exit 0**; `npm.cmd run build` and `npm.cmd test` failed on host due to Windows Application Control blocking `frontend/node_modules/@rollup/rollup-win32-x64-msvc/rollup.win32-x64-msvc.node` (`ERR_DLOPEN_FAILED`).
  - Inside `platform-frontend` Linux container: `docker exec platform-frontend npx tsc --noEmit` → **exit 0**; `docker exec platform-frontend npm run build` → **exit 0** (`vite v6.4.6`, 29 modules, `2.95s`); `docker exec platform-frontend npm test` → **exit 0**, **`2 passed, 0 failed, 0 skipped`** (`vitest v5.1.2`, `4.51s`).
- **Backend Docker rebuild:** Rebuilt and recreated **only** `backend` (`docker compose build backend` + `docker compose up -d --no-deps backend`; `postgres` and `frontend` untouched).
  - `docker exec platform-backend alembic heads` → **`0002_integrity_hardening (head)`**
  - `docker exec platform-backend alembic current` → **`0001_initial_schema`**
  - `platform_internal.alembic_version` → **`0001_initial_schema`** (confirmed untouched; both disposable DBs dropped cleanly).
  - `GET http://localhost:8000/api/v1/health` & `GET http://localhost:5173/api/v1/health` → HTTP `200`, `phase: 2`, `status: "ok"`, `database_status: "connected"`.
- **Git & phase boundaries honored:** `git diff --check` exited `0`; nothing staged, committed, or pushed; Phase 3 not started.

---

## 2026-12-21 — Phase 3A: Telemetry Ingestion API

Implemented inbound telemetry ingestion on top of the committed Phase 2 foundation (`b2a0b07`):

- **Created `backend/app/api/telemetry.py`:**
  - `POST /api/v1/telemetry/events` accepting either a single `TelemetryEvent` or `TelemetryBatchRequest` (`1` to `100` events, max `1 MiB` payload via `Content-Length` guard).
  - Reuses existing Pydantic v2 contracts, `TargetRepository`, `TelemetryEventRepository`, and `AuditEventRepository` (`scope="platform_internal"`, `category="internal_db_write"`).
  - Enforces target existence (`404`), service existence (`404`) and target ownership (`422`), idempotent `event_id` deduplication for the same target (`200 OK`), cross-target `event_id` conflict rejection (`422`), single-transaction batch atomicity, and safe `503` handling without leaking DSNs/credentials.
- **Updated `backend/app/db/__init__.py`:** re-exported `RelationshipIntegrityError`.
- **Updated `backend/app/api/__init__.py` & `backend/app/main.py`:** mounted `telemetry_router`, bumped `PHASE_NUMBER = 3` (`version="0.3.0-alpha"`), added `DatabaseNotConfiguredError` / `DatabaseConnectionError` → `503` handler.
- **Tests:** updated `phase == 3` in `test_health.py` and `test_database_and_models.py`; added `backend/tests/test_telemetry_ingestion.py` (8 integration tests on disposable `platform_test_phase3a`).
- **Verification:**
  - `.\.venv\Scripts\python.exe -m pytest` → **`38 passed, 0 failed, 0 skipped, 1 warning in 7.86s`**.
  - Rebuilt & recreated `platform-backend` only (`docker compose build backend` + `up -d --no-deps backend`).
  - `platform-frontend` container: `npx tsc --noEmit` exit `0`, `npm test` **`2 passed, 0 failed, 0 skipped`**.
  - `platform_internal.alembic_version` confirmed untouched at `0001_initial_schema`.
  - Live `GET /api/v1/health` (direct & proxied) → HTTP `200`, `phase: 3`, `database_status: "connected"`; `POST /api/v1/telemetry/events` with `{"events":[]}` → HTTP `422`.

---

## 2026-12-21 — Phase 3B: Target A Simulator, Telemetry Generation & Isolated Failure Injector

Implemented Target A simulator stack on isolated network `target_a_net` (uncommitted):

- **`simulators/database/init.sql`:** Creates `products` and `orders` tables with seed data in `target_a_shop`.
- **`simulators/shop-api/`:** Independent FastAPI app (`app/config.py`, `app/db.py`, `app/telemetry.py`, `app/main.py`) with configurable SQLAlchemy pool (`pool_size=3, max_overflow=2, pool_timeout=0.5`), read-only shop routes (`/health`, `/api/products`, `/api/orders`, `/metrics`), and read-only observability routes (`/observability/telemetry`, `/observability/dependencies`) emitting all 6 contract-compatible telemetry types (`metric`, `log`, `trace`, `heartbeat`, `service_health`, `change`) with `is_simulated=True`.
- **`failure-injector/`:** Operationally separate service (`controller.py`, `app.py`, `pyproject.toml`) opening/closing real `psycopg` connections against `target-a-postgres` (`max_connections=20`) via `/scenarios/db-exhaustion/start` and `/scenarios/db-exhaustion/stop`.
- **Docker Compose & `.env.example`:** Added `target-a-postgres` (`:5433`), `target-a-shop-api` (`:8001`), and `target-a-failure-injector` (`:8090`) on `target_a_net`, completely isolated from `platform_internal`.
- **Verification:**
  - `simulators/shop-api/tests/test_shop_api.py` → **`5 passed, 0 failed, 0 skipped, 1 warning in 1.93s`** (validates health, DB connectivity, shop APIs, all 6 telemetry types against `parse_telemetry_event`, DB exhaustion + `503` + `ERROR` logs/traces + recovery, and zero control access from `platform-backend`).
  - `backend` pytest suite → **`39 passed, 0 failed, 0 skipped, 1 warning in 7.13s`**.
  - Live Docker cycle: `start` (`18` held connections) → `shop-api /health` `"degraded"` (`19/20` active) → `stop` → `shop-api /health` `"healthy"` (`1/20` active).
  - `platform_internal.alembic_version` confirmed untouched at `0001_initial_schema`.

---

## Next Gate

## 2026-12-21 - Phase 3D gap closure

- Added strict fixed destination validation for bridge, collector ingestion, and Target A observability configuration; invalid scheme/host/port/path/query/userinfo fails closed.
- Replaced post-buffer response sizing with bounded streamed reads. Added collector internal audit records/status and a process healthcheck.
- Automated Compose-stack E2E passed: normal -> manual external exhaustion -> recovery; persisted incident log and health-transition change evidence was asserted. Container DNS isolation checks rejected both Target A PostgreSQL and failure-injector names from backend and collector.

## 2026-12-21 - Phase 3C verification closure

- Docker backend suite: **45 passed, 1 Starlette deprecation warning**. Target A simulator suite: **5 passed, 1 warning**.
- `platform-frontend`: TypeScript check passed; Vitest **2 passed**; production build passed.
- Live normal -> manually held 18 PostgreSQL connections/degraded health -> released connections/healthy recovery collection completed with collector failures `0`.
- Network inspection confirmed backend and collector are platform-only; bridge is the sole dual-network service. Internal Alembic revision remains `0001_initial_schema`; bootstrap rerun resulted in one target and two services.

## 2026-12-21 - Phase 3C integration implementation

- Added a fixed-endpoint GET-only Target A telemetry bridge and a platform-network collector.
- Added six adapters with strict capability/path allowlisting, timeout, response-size bound, and Pydantic output validation.
- Added collector unit tests for six routes, malformed/unavailable/oversized responses, and bounded duplicate-safe submission.
- Runtime verification is pending: this shell has no Docker executable and its Python interpreter lacks the backend dependencies.

Phase 3B is complete and verified (changes uncommitted in working tree). Waiting for explicit user approval before committing Phase 3B and starting **Phase 3C — Read-only target adapters, fail-closed safety guard, and Target B simulator**.
