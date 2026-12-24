# the platform

## Phase 6B security and readiness review

**Demo security boundary:** the application has no user authentication or authorization. Anyone able to reach its backend can read platform data and submit internal telemetry, investigations, reports and record-only reviews. Reviewer names are self-declared and unverified; approval does not execute remediation or grant operational authorization. Compose source now binds published demo ports to `127.0.0.1` by default, including both databases and the simulator injector. `DEMO_BIND_ADDRESS` and `INJECTOR_BIND_ADDRESS` are explicit overrides, not security controls. Loopback still permits access by local processes. Compose supplies known local-development database password defaults; replace them with unique secrets for any non-disposable deployment. Use only a trusted demonstration machine; production requires authenticated, authorized access, TLS, secret management, network controls and security review.

The detection worker's new Compose health probe uses a local progress marker: a failed scan or unresolved target failure reports unhealthy, and a stale marker detects lack of progress. It waits for the first complete target sweep before reporting healthy, which can exceed Docker's start period with many targets. A single slow target can also exceed the staleness threshold despite individual SQL statements remaining within their timeouts; inspect logs before diagnosing the cause. A successful retry clears the failure; disabled detection is reported healthy only when explicitly disabled. The marker contains no telemetry or credentials. It is process-local, does not prove detection completeness, and is not exposed through backend health. A deleted target that previously failed can leave the probe degraded until worker restart. The bridge now enforces a 512,000-byte streamed limit on both telemetry and dependency responses. Frontend GET requests time out after 12 seconds and retain existing cancellation behavior. Docker build context excludes `.env`, PEM and key files; use a proper secret manager outside the demo.

Verification: non-destructive backend regression **100 passed, 2 skipped**, plus **1** standalone schema-isolation test passed. Two database/ingestion test modules were excluded from the regression command because their fixtures drop/recreate databases; the standalone test did not use those fixtures. A subsequent focused worker/bridge run, including the health-command regression, passed **15 tests**. Frontend TypeScript passed, **29 tests passed**, and production build passed. The two skipped tests require the opt-in simulator harness. Both existing fixture incidents, investigations and reports were read successfully without mutation. Browser automation was unavailable. No live provider or fault-injector request was made.

The running nine containers were healthy during the check, but the existing published ports were bound to all host interfaces. The loopback defaults, bridge limit, frontend timeout and new worker probe are **source changes not yet deployed**. Applying all revised host bindings requires recreating the published services, including both databases and the simulator; this interrupts the demo. Recreating the worker also starts its normal internal detection scans, which can create or update platform incident/evidence records. After reviewing these effects, `docker compose up -d --build` applies the Compose changes without removing volumes; no migration is required. Verify `docker compose ps`, worker logs and health, host port bindings, and the read-only incident/report views afterward. Do not use fault injection for this verification.

## Phase 6A automatic detection

The Compose `detection-worker` runs the existing deterministic detector against committed telemetry in the **internal platform database**. It has no target-network or LLM access. It discovers registered targets in bounded, UUID-ordered batches, skips targets whose relevant metric/log/service-health count and latest ingestion time are unchanged, and commits each target separately. The existing PostgreSQL per-target transaction lock also serializes automatic and manual detection. A failed target is rolled back and retried on a subsequent scan; startup rescans targets after a restart. `POST /api/v1/incidents/detect` remains available. Investigation and report generation still require explicit user actions.

Configure `AUTO_DETECTION_ENABLED` (default `true`), `AUTO_DETECTION_INTERVAL_SECONDS` (30), `AUTO_DETECTION_BATCH_SIZE` (25), and `AUTO_DETECTION_STATEMENT_TIMEOUT_SECONDS` (20). Each cycle waits for processing to finish before its next interval; with many targets a full scan takes multiple intervals. The worker's change cache is in memory and capped at 1,024 targets; restart or eviction can cause a safe repeat scan. Counts scan relevant stored telemetry per target and can become expensive as data grows. The detector still considers at most the latest 5,000 events per target; late or older events outside that selection can be missed. PostgreSQL revision `0002_integrity_hardening` is required. See Phase 6B above for the new source-level worker health probe and its limitations.

To deploy from `incident-platform`, run `docker compose up -d --build backend detection-worker`. Starting the worker initiates scans and may create or update **internal** incident and evidence records from existing telemetry. Inspect `docker compose ps` and `docker compose logs --tail 100 detection-worker`; use `GET /api/v1/health` and `GET /api/v1/incidents` for read-only checks. To pause automatic detection set `AUTO_DETECTION_ENABLED=false` in the deployment environment and recreate the worker. No migration is required. No live fault injection was performed in this verification.

Verification: backend regression **110 passed, 2 skipped, 1 deselected** (the destructive migration downgrade/upgrade test was not run); the seven automatic-worker tests passed in an isolated database. Frontend type check, **27 tests**, and production build passed. Compose configuration validated. The existing eight running containers were healthy; `platform_internal` was at `0002_integrity_hardening` and network isolation was unchanged. The new worker and phase-6 health metadata were not deployed or live-tested in this session; the running backend still reported phase 3. Both skipped tests are opt-in simulator tests. No live provider quota was used.

## Phase 5E readability and operator refinement

Meaningful incident, investigation, evidence, recommendation and review content now uses larger body text, stronger contrast, more line spacing and wrapping for long identifiers. The evidence timeline shows 25 matching events per page; search and type filtering reset to the first page, and navigation retains the selected investigation context. Failed incident, investigation and report reads offer in-place GET-only retries.

If a review submission cannot be confirmed, the review controls require a successful report reload before another submission. A conflict still reloads the persisted decision when possible. This protects against retrying an action whose outcome is unknown; review remains an explicit, immutable, record-only internal operation. No new dependency, backend change or migration was introduced.

Verification: TypeScript passed; **27 frontend tests passed** using `npm.cmd test -- --maxWorkers=1`; production build passed. Live read-only backend checks returned health `ok`, database `connected`, and both existing 404-event investigation fixtures with their approved/rejected review states. No live mutation or provider call was made. Browser automation was unavailable: comfort at 100% zoom, desktop/tablet/mobile layout, contrast and keyboard behavior require manual verification. This source has not been deployed in this session.

## Phase 5D product experience

The light Nexora interface uses a violet and coral identity, a workflow-oriented overview and an incident severity breakdown calculated from the latest returned incident records. Incident detail is organized into Overview, Investigation and Report & review; these sections stay mounted when switching so users retain their place and inputs. Investigation offers Assessment, Hypotheses, and Evidence & timeline views. Reports offer Executive summary, Recommendations & review, and Supporting record views. The evidence timeline remains searchable and filtered; the backend does not supply a direct evidence-to-telemetry mapping.

Existing monitoring, snapshot history, explicit investigation and report actions, and confirmed record-only decisions remain available. Opening an incident makes GET requests only. Approval is not execution or operational authorization, and reviewers are self-declared and unverified. Scores are uncalibrated heuristics; the dashboard distribution is limited to the 500 returned records. No dependencies, backend changes or migrations were added.

Verification: TypeScript check passed, **22 frontend tests passed**, production build passed, and the local Vite proxy returned health plus both existing diagnosed and inconclusive fixtures through GET requests. No live mutation or provider request was made. Browser automation was unavailable, so desktop, tablet and mobile visual, keyboard and overflow checks remain manual and the redesign has not been deployed in this session. From `incident-platform`, run `docker compose up -d --build frontend` to deploy; then open the incident register and inspect the overview, investigation sections, report sections and existing review at desktop, tablet and mobile widths. Do not click investigation, generation or review actions unless those internal writes are intended.

## Phase 5C reporting and human review frontend

Incident detail loads existing report history with `GET /api/v1/incidents/{id}/reports` and the latest investigation with GET. An explicit Generate report action calls `POST .../reports`, using the latest persisted investigation rather than the snapshot selected in the investigation viewer; unchanged snapshots reuse reports. Report history exposes version, creation time, snapshot association and the report's own review state. Report detail is reloaded through `GET .../reports/{report_id}` after a decision or conflict; recommendation data is included in the report response. The existing recommendations GET endpoint also remains available.

The executive report presents diagnosis, uncalibrated confidence, hypotheses, supporting and contradictory evidence identifiers, timeline metadata, dependencies, observed/inferred causal steps, recovery, limitations and provider status. Recommendations show risks, impact, prerequisites, and generic operator-assessed validation and rollback plans. Review requires a reviewer name, optional reason and explicit confirmation before `POST .../reports/{report_id}/recommendations/{recommendation_id}/decisions`. A 409 triggers a report reload. Decisions are immutable; reviewer identities are self-declared and unverified. Approval is record-only: it neither executes remediation nor grants operational authorization.

Verification: TypeScript passed, **18 frontend tests passed**, and production build passed. Read-only live GET checks confirmed both version 1 fixtures: diagnosed 0.70 with approved capacity review, and inconclusive 0.00 with rejected evidence collection. Both have unverified reviewer identity and report remediation as not executed. No live report-generation, decision or investigation POST was performed; browser automation was unavailable. The Phase 5C source was not deployed in this session. No dependencies or backend changes were added.

## Phase 5B investigation workspace

Incident detail loads the latest investigation and up to 50 history snapshots with `GET /api/v1/incidents/{id}/investigation` and `GET /api/v1/incidents/{id}/investigation/history`. It displays the recorded workflow stages, deterministic diagnosis and uncalibrated scores, hypothesis components and evidence IDs, filterable telemetry metadata, causal relationships, dependency and recovery observations, limitations, and provider status. Evidence IDs cannot be mapped directly to telemetry IDs from the current response. Historical limitation text is shown as recorded even when it conflicts with a snapshot's provider status.

The Start or Refresh investigation button explicitly sends `POST /api/v1/incidents/{id}/investigation` or `POST .../investigation?refresh=true`; refresh may reuse an unchanged snapshot. The synchronous request may use a configured LLM provider within backend limits. Opening an incident never starts it, and duplicate submissions are blocked. No browser-to-provider calls, target writes, automatic reports or remediation are introduced. The incident register has a Clear filters control. Reporting and approval are described in the Phase 5C section above.

Phase 5B verification: TypeScript check passed, **10 frontend tests passed**, and the production build passed. Live GETs confirmed the closed diagnosed snapshot `5d5a977b-dcf9-4b97-81ed-1a63f3d366f2` (0.70, deterministic fallback) and closed inconclusive snapshot `2fa86ef1-8e89-4ae6-b0ef-71fba26782c9` (selected confidence 0.00, leading hypothesis 0.55, validated advisory). No live investigation POST or provider request was made. Browser automation was unavailable, so desktop/mobile rendering was not independently checked in this phase.

## Phase 5A monitoring frontend

The light-theme React workspace provides a platform health overview, a recent incident dashboard, and a searchable, filterable incident register with detail views. It polls `GET /api/v1/health` and `GET /api/v1/incidents?limit=500` every 30 seconds without overlapping requests; opening an incident calls `GET /api/v1/incidents/{id}`. Requests are canceled on unmount. The Vite `/api` proxy targets `VITE_PROXY_TARGET` (default `http://127.0.0.1:8000`; Compose uses `http://backend:8000`). `VITE_API_BASE_URL` optionally selects a browser-accessible backend. No detection, investigation, report, provider, or target-write requests are made by the dashboard.

Counts describe only the latest 500 returned incident records, not lifetime totals. There is no current general GET API for target/service health or telemetry listings; the UI labels those unavailable instead of inventing values. Service names are not returned by the incident API, so available service IDs are displayed. Investigation snapshots include bounded telemetry metadata; reporting and approval interfaces are reserved for later phases.

Verification: `npx.cmd tsc --noEmit`, `npm.cmd test` (4 passed), and `npm.cmd run build` passed. The local Vite proxy returned live health, six incidents and matching incident detail from the backend. Browser desktop/mobile visual inspection was unavailable; responsive styles are implemented but not visually verified. No new dependencies were added.

From `incident-platform/frontend`, run `npm.cmd install` if dependencies are missing, then `npm.cmd run dev`; open `http://localhost:5173`. With Docker Compose installed, from `incident-platform` run `docker compose up -d --build frontend` and open the configured frontend port (default 5173). These commands do not initiate incident detection or investigation.

## Phase 4C reports and human review

Generate a report from the latest completed investigation with `POST /api/v1/incidents/{incident_id}/reports`. Retrieve the latest report with `GET /api/v1/incidents/{incident_id}/reports/latest`, history with `GET /api/v1/incidents/{incident_id}/reports`, and an individual report with `GET /api/v1/incidents/{incident_id}/reports/{report_id}`. Recommendations are available at `GET /api/v1/incidents/{incident_id}/reports/{report_id}/recommendations`.

Record a review with `POST /api/v1/incidents/{incident_id}/reports/{report_id}/recommendations/{recommendation_id}/decisions` and JSON such as `{"decision":"approved","reviewer":"operator","reason":"reviewed"}`. The reviewer identifier is self-declared and is not authenticated. Approval is a record only; no action is executed. A recommendation starts at `pending_review`; an identical decision can be retried and a conflicting decision returns 409. New report snapshots have separate approvals.

Recommendations are deterministic and use the selected investigation hypothesis and its validated supporting evidence. Inconclusive results recommend further verification; closed incidents are marked retrospective. Reports retain the investigation snapshot identity, evidence-backed timeline, hypotheses, confidence components, causal chain, recovery observations and limitations. Scores are uncalibrated heuristics, not statistical probabilities. Report generation makes no provider calls and no target writes. Existing database models are reused without a migration.

Verification on 2026-12-22: focused Phase 4C suite **8 passed** in **3.23s**; the complete backend suite passed **104**, failed **0**, skipped **2** in **48.33s**, with one existing Starlette/httpx warning. The opt-in simulator tests were skipped. Eight existing containers were healthy and backend/collector remained on the platform network only. The new Phase 4C endpoints have not been deployed to the running containers by this task.

To rerun the local tests without using provider quota, from `incident-platform/backend` in PowerShell:

```powershell
$env:LLM_PROVIDER = 'none'
.\.venv\Scripts\python.exe -m pytest tests\test_reports.py -q
.\.venv\Scripts\python.exe -m pytest -q
```

The user reported prior live verification of Gemini and Groq adapters and a Gemini end-to-end investigation, with an inconclusive outcome retained, capacity confidence 0.55, availability confidence 0.20, one snapshot and one provider attempt reserving 5,120 of 40,000 units. Normal and explicit-refresh snapshot reuse reportedly passed. Those cloud checks were not repeated in this task. Groq live end-to-end and live budget exhaustion remain unverified. `.env.example` lists the provided model identifiers and limits with `LLM_PROVIDER=none` by default.

## Phase 4B final verification — 2026-12-22

The optional provider can be selected with `LLM_PROVIDER=none`, `groq`, or `gemini`. For Gemini set `GEMINI_API_KEY` and `GEMINI_MODEL`; optional `GEMINI_TIMEOUT_SECONDS` defaults to 5 (maximum 15) and `GEMINI_MAX_TOKENS` defaults to 512 (64–1024). Groq uses the corresponding `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_TIMEOUT_SECONDS`, and `GROQ_MAX_TOKENS`. Model availability and credentials are operator choices. Do not commit credentials.

`LLM_DAILY_REQUEST_BUDGET` defaults to 10 and `LLM_DAILY_TOKEN_BUDGET` defaults to 40,000. Each request reserves 4,096 input allowance units plus its configured output cap. Reservations and sanitized outcomes are persisted in internal audit records and reset by UTC day, surviving process restarts. These conservative reservations are not a provider billing guarantee. A per-incident lock, persisted attempt key and unchanged-snapshot reuse prevent uncontrolled retries and duplicate calls. Collection and detection do not call providers.

Providers receive deterministic candidate categories, evidence IDs and status, without raw telemetry. Responses are schema-validated and restricted to existing categories and supporting IDs. Unvalidated provider prose is discarded and explanations are rendered locally. Deterministic scoring alone controls diagnosis. Missing credentials, budgets or provider failures use deterministic fallback. The deployed provider is `none`; live Gemini and Groq verification remains pending.

The uncalibrated capacity heuristic retains its 0.70 selection threshold. Its corroboration can use three consecutive saturated database measurements, a dependency observation within five minutes, a dependent-service acquisition error, failed trace and degraded health. Timing and dependency are evidence, not proof. The live simulator incident produced 0.70 for capacity pressure and 0.35 for availability; both the health and metric incidents later closed. Focused tests **37 passed, 1 warning in 6.01s**. Full backend **96 passed, 2 skipped, 1 warning in 66.73s**. The earlier opt-in live run passed in 53.73s; after final source changes the saved incident was refreshed against the deployed engine without another injection.

## Phase 4B dependency observations and optional Groq

The collector records a genuine timestamped dependency observation in the internal audit table at most once per edge per UTC minute. The edge's first-observed timestamp is preserved. Investigation uses only observations within its bounded incident window and records the observation ID; it does not infer uninterrupted dependency existence. Retrieval is capped at 500 observations and 100 adjacent edges.

To enable the optional provider, set `LLM_PROVIDER=groq`, `GROQ_API_KEY`, and `GROQ_MODEL` in the deployment environment. Optional `GROQ_TIMEOUT_SECONDS` defaults to 5 (maximum 15) and `GROQ_MAX_TOKENS` defaults to 512 (64–1024). The provider sends only deterministic candidate categories, evidence IDs and status to the fixed Groq endpoint, with no raw telemetry messages or tool access. Structured response categories and evidence IDs are validated against the selected supporting evidence. Provider prose is advisory and is not semantically verified; it cannot change deterministic scores, status or cause. Missing configuration, timeout, rate limits and malformed/provider errors use deterministic fallback. Groq is unconfigured in the verified deployment, so live provider verification remains pending.

Verification: focused investigation/provider/collection tests **26 passed in 5.32s**; full backend **85 passed, 2 skipped in 49.96s**, each with one existing Starlette/httpx warning. The opt-in local simulator harness passed on its third attempt in 61.04s. It produced a high service-health incident and a critical metric incident. Investigation returned inconclusive with two 0.35 hypotheses, an empty causal chain and deterministic fallback. Health recovered during the harness; the metric incident closed after three fresh normal samples. The first attempt lacked a request failure; the second baseline found a historical metric incident from that attempt, which was subsequently resolved using normal observations.

> Phase 4B Target A integration update, 2026-12-21: the deployed collector reads the simulator's fixed GET-only dependency endpoint through the bridge and records validated, target-scoped directed edges. Shared normalization recognizes database-wide `pg_active_connections`/`max_connections` separately from `pg_connections_active`/`pool_max`. Focused suites: 41 passed; full backend: 80 passed, 2 opt-in tests skipped. The historical incident remains inconclusive because the newly observed dependency postdates its investigation window.

> Phase 4B retrieval update: the investigation source now reserves up to 100 records each for metrics, logs, traces, service health and changes, prioritizing observations near the incident. Persisted dependency edges within the same 15-minute incident window can connect related services. `POST .../investigation?refresh=true` creates a new audited snapshot when the selected evidence changes; `GET .../investigation/history` returns up to 50 prior snapshots. The existing development backend must be rebuilt to serve these new source changes.

> Verification after this update: focused investigation suite **6 passed, 1 warning in 5.87s**; full backend **75 passed, 2 skipped, 1 warning in 47.39s**. Skipped tests require the opt-in live simulator harness. The warning is the existing Starlette/httpx deprecation.

## Phase 4B investigation (historical baseline)

`POST /api/v1/incidents/{incident_id}/investigation` creates a bounded deterministic investigation snapshot. `GET` at the same path retrieves it. Repeat POSTs return the existing snapshot. The workflow reads internal persisted telemetry and dependencies, records stages and evidence, and preserves the incident lifecycle. Telemetry is treated as data, not instructions. No provider is required; the provider protocol is an interface for future implementations and currently has no configured provider implementation.

The current evaluator considers capacity and availability hypotheses. Capacity confidence is 0.35 for observations plus 0.35 for a capacity log and metric on the same service within five minutes, minus 0.15 for contradictory healthy observations. A unique score of at least 0.70 selects a tentative diagnosis; otherwise the result is inconclusive. These weights are MVP heuristics, not calibrated probabilities. Up to 500 events within 15 minutes of the incident window and 100 adjacent dependency edges are considered. An incident without service-linked evidence cannot discover additional services. Results are snapshots and do not refresh automatically. Temporal correlation is not proof of cause. Phase 4C reports are not generated.

Phase 4B verification: focused investigation suite **3 passed, 1 warning in 2.24s**. Full backend suite **72 passed, 2 skipped, 1 warning in 48.80s** before the final evidence-isolation adjustment; the focused suite passed after that adjustment. The existing recovered development incident was investigated without contacting Target A and returned inconclusive, with three service-health evidence records supporting an availability hypothesis scored 0.35 and independent causal evidence missing.

> Phase 4A live verification, 2026-12-21: the opt-in local simulator test passed. A degraded health transition created one high-severity `service_health` incident with four telemetry-linked evidence records. Repeated detection created no duplicate, and the incident closed after fresh healthy telemetry. Eight services remained healthy after cleanup.

> Deployment update, 2026-12-21: `platform_internal` is now at `0002_integrity_hardening`; the rebuilt backend and collector are running. Backup and verification details are in HANDOVER.md. Fresh health telemetry has normalized status. Live abnormal incident and recovery verification remains pending suitable naturally occurring evidence.

Read-only, system-agnostic incident root cause analysis platform built for the FedEx x IITM SMART Center Hackathon.

> **Current Phase:** Phase 4A — incident detection and classification, implemented and verified against isolated PostgreSQL revision `0002_integrity_hardening`. Development deployment awaits migration approval.
> Target A (`target-a-shop-api` on `:8001` backed by `target-a-postgres` on `:5433`) generates contract-compatible simulated telemetry (`metric`, `log`, `trace`, `heartbeat`, `service_health`, `change`) and supports PostgreSQL connection-exhaustion injection via the operationally separate `target-a-failure-injector` (`:8090`) on isolated `target_a_net`. `platform_internal` remains at `0001_initial_schema`.

## Architectural Principles

- **Strictly read-only toward investigated targets.** Target adapters (planned for Phase 3) expose only named read operations behind a fail-closed safety guard and audit log.
- **Internal DB vs. target DB separation.** The PostgreSQL container in `docker-compose.yml` is strictly for **the platform's** internal state (incidents, evidence, reports, audit records). It is never an investigated target database.
- **Deterministic core, optional LLM.** The investigation workflow must run without any LLM. Ollama and Azure OpenAI will be optional explanation providers only.
- **Ground-truth isolation.** Evaluation labels must remain outside the live analysis database and inaccessible to diagnosis queries/workflows.
- **Evidence integrity.** All future simulator telemetry will be labelled as simulated (`is_simulated: true`).

## Repository Layout

```text
incident-platform/
├── .env.example               # Local environment configuration template
├── .gitignore                 # Excludes secrets, venvs, node_modules, dist, coverage, backend/build/
├── .dockerignore              # Excludes secrets, venvs, node_modules, dist, backend/build
├── docker-compose.yml         # Internal postgres + backend + frontend
├── README.md                  # Setup, migration, and verification instructions
├── PROJECT_STATUS.md          # Phase progress and current status
├── DEVELOPMENT_LOG.md         # Chronological engineering log
├── ARCHITECTURE.md            # Approved 10-layer architecture & Phase 2.1 ER/constraints
├── HANDOVER.md                # Comprehensive self-contained handover for teammates / AI agents
├── docker/
│   ├── backend.Dockerfile     # Python 3.13 slim image (includes alembic/)
│   └── frontend.Dockerfile    # Node 22 Alpine image
├── backend/
│   ├── pyproject.toml         # FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, psycopg[binary]
│   ├── alembic.ini            # Alembic config (path_separator = os; reads DATABASE_URL from env/Settings)
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── 0001_initial_schema_initial_phase_2_schema.py
│   │       └── 0002_integrity_hardening_phase_2_1.py
│   ├── app/
│   │   ├── main.py            # FastAPI app, lifespan, CORS, correlation IDs, live /api/v1/health
│   │   ├── core/config.py     # Pydantic BaseSettings (secret-safe logging)
│   │   ├── models/telemetry.py# Validated Pydantic v2 contracts (6 telemetry event types)
│   │   ├── db/                # base.py, session.py, models.py (10 tables), repositories.py
│   │   └── (empty package skeletons for Phases 3–5)
│   └── tests/                 # test_health.py (7), test_telemetry_contracts.py (14), test_database_and_models.py (8)
├── frontend/
│   ├── package.json           # React 19, TypeScript, Vite 6, Tailwind CSS 4, Vitest 5
│   ├── vite.config.ts         # API proxy (/api -> VITE_PROXY_TARGET or http://127.0.0.1:8000)
│   ├── tsconfig.json
│   └── src/
│       ├── App.tsx            # Minimal live /api/v1/health status shell (no mock data)
│       └── tests/App.test.tsx # Vitest tests for live status and error handling (2 tests)
├── simulators/                # Placeholder (.gitkeep) — Phase 3
├── failure-injector/          # Placeholder (.gitkeep) — Phase 3 (isolated from platform)
└── docs/                      # Placeholder (.gitkeep)
```

> Note: `backend/build/` may exist locally from setuptools packaging; it is preserved on disk and ignored via `.gitignore` and `.dockerignore`.

## Windows / PowerShell Prerequisites & Notes

Verified on this workspace:
- **Python:** `3.13.15` (`pip 26.2.1` system / `26.3.1` in `backend/.venv`)
- **Node.js / npm:** `v24.19.0` / `npm.cmd 11.17.0`
- **Docker Desktop:** `29.10.2` (Docker Compose `v5.8.1`), WSL 2 backend (`linux/x86_64`)

### PowerShell-specific caveats
1. **`npm.ps1` is blocked by execution policy.** Use `npm.cmd` and `npx.cmd` instead of `npm` / `npx`.
2. **Windows Application Control policy blocked `backend\.venv\Scripts\pip.exe`.** Invoke Python tooling via the interpreter module form: `.\.venv\Scripts\python.exe -m pip`, `-m pytest`, and `-m alembic`.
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
- Internal PostgreSQL container: `localhost:5432`, database `platform_internal`, owner/role `platform_dev` (note: there is no database named `platform_dev`).
- Target A Shop API (simulated, isolated `target_a_net`): `http://localhost:8001/health`, `/api/products`, `/api/orders`, `/metrics`, `/observability/telemetry`, `/observability/dependencies`
- Target A PostgreSQL (simulated, disposable): `localhost:5433`, database `target_a_shop`, user `shop_user`
- Target A Failure Injector (simulator-only, isolated `target_a_net`): `http://localhost:8090/health`, `POST /scenarios/db-exhaustion/start`, `POST /scenarios/db-exhaustion/stop`

## Database Migrations (Alembic)

Current migration status:
- **Repository head:** `0002_integrity_hardening` (revises `0001_initial_schema`)
- **Live `platform_internal` DB:** currently at **`0001_initial_schema`** (`0002` has **not** been applied yet)
- **Running `platform-backend` container:** rebuilt with Phase 2.1 (`alembic heads` → `0002_integrity_hardening (head)`, `alembic current` → `0001_initial_schema`)

Read-only status checks:

```powershell
docker exec platform-backend alembic current
docker exec platform-backend alembic heads
docker exec platform-postgres psql -U platform_dev -d platform_internal -c "SELECT * FROM alembic_version;"
```

From the host (`backend/`):

```powershell
$env:ALEMBIC_DATABASE_URL = "postgresql+psycopg://platform_dev:change_me_local_dev_only@localhost:5432/platform_internal"
.\.venv\Scripts\python.exe -m alembic heads
.\.venv\Scripts\python.exe -m alembic current
# Do NOT run upgrade/downgrade against platform_internal without explicit approval:
# .\.venv\Scripts\python.exe -m alembic upgrade head
```

## Running Tests & Natively

### Backend (`backend/`)

```powershell
cd C:\FedEx\incident-platform\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

> `tests/test_database_and_models.py` and `tests/test_telemetry_ingestion.py` run real Alembic and ORM integration tests against disposable databases (`platform_test_phase2`, `platform_test_phase2_preflight`, `platform_test_phase3a`) on the running PostgreSQL container, then drop them. The backend suite collects and runs **38 tests** (`9` DB/migration + `7` health + `14` telemetry contracts + `8` ingestion API).

### Frontend (`frontend/`)

```powershell
cd C:\FedEx\incident-platform\frontend
npm.cmd install
npx.cmd tsc --noEmit
npm.cmd run build
npm.cmd test
npm.cmd run dev
```

## API Contracts (Phase 3A)

### `GET /api/v1/health`

Returns JSON and echoes `X-Request-ID` in the response header:

```json
{
  "status": "ok",
  "platform": "the platform",
  "phase": 3,
  "request_id": "<uuid4-or-valid-inbound-id>",
  "llm_provider": "none",
  "database_status": "connected"
}
```

Possible `database_status` values: `"connected"`, `"not_configured"`, `"unavailable"` (when `"unavailable"`, `status` becomes `"degraded"` and no database credentials or DSN details are returned).

### `POST /api/v1/telemetry/events`

Accepts either a single `TelemetryEvent` JSON object or a bounded batch `{"events": [...]}` (`1` to `100` events, max `1 MiB` payload). Validates all events via the Phase 2 Pydantic v2 contracts, verifies `target_id` and `service_id` ownership in PostgreSQL, deduplicates idempotent `event_id` replays for the same target (`200 OK`), rejects cross-target `event_id` conflicts (`422`), persists atomically in one transaction, and records an internal `internal_db_write` audit event. Returns `201 Created` when new events are persisted.

## Phase 4A incident detection

- `POST /api/v1/incidents/detect` with `{"target_id":"<uuid>"}` evaluates persisted telemetry and returns created/touched incident IDs and evidence counts.
- `GET /api/v1/incidents` supports `target_id`, `status`, `severity` and `limit` (1–500). `GET /api/v1/incidents/{incident_id}` returns the classification, affected service, rationale and incident timestamps.
- Health transitions from healthy to degraded/unhealthy are high/critical. Two matching connection-capacity errors within five minutes can support an unhealthy transition on the same service. Independent metric conditions have separate incident identities.
- Metric breaches require three consecutive samples within five minutes. The MVP policy constants in `backend/app/detection/engine.py` define high/critical thresholds: active PostgreSQL connections at 90%/95% of reported pool capacity, and `error_rate`/`error_rate_ratio` at 0.05/0.10. A latest sample meeting the critical threshold classifies the sustained breach as critical. These are configurable MVP policies, not universal industry standards.
- A subsequent healthy health observation resolves a health incident. A metric incident requires three consecutive samples of that same metric below the high threshold within five minutes. Ongoing incidents reuse their identity regardless of elapsed time; recovery allows distinct recurrence. Evidence retains original telemetry record references.
- Detection evaluates the most recent 5,000 target events in chronological order. Signals outside the window, missing health fields, unsupported metrics, and gaps without explicit recovery have limited coverage. Standalone log incidents have no automated log-specific recovery rule. Root cause investigation is deferred.

Verification on 2026-12-21: focused backend tests **19 passed** in 38.49s; full backend **69 passed, 1 skipped** in 45.23s (one existing Starlette/httpx warning in each). The opt-in live injector test was skipped to keep targets read-only during verification. The running development database remains at `0001_initial_schema`. All nine read-only `0002` preflight checks returned zero violations. At inspection, 800/800 legacy health events lacked persisted `health_status`. Obtain explicit migration approval, then deploy the updated backend and collect fresh normalized telemetry before running live detection.

## Documentation Index

## Phase 3C collection path

Phase 3D verification adds fail-closed fixed destinations, streamed bounded reads, internal collection audit events, and an automated Compose-stack normal -> exhaustion -> recovery test. The failure injector remains operator-only and is not reachable from the backend or collector networks.

`telemetry-collector` polls six fixed read-only bridge capabilities and sends bounded batches only to `POST /api/v1/telemetry/events`. `target-a-telemetry-bridge` is the sole dual-network component: it exposes only six GET endpoints on `platform_internal` and reads only Target A's fixed observability feed on `target_a_net`. The backend and collector never join `target_a_net`; neither has Target A database or failure-injector access. Start/stop exhaustion manually through the simulator-only injector, then generate shop traffic and allow one polling interval for normal, incident, and recovery evidence.

`demo-bootstrap` idempotently registers the three fixed simulated metadata UUIDs (Target A, Shop API, Shop DB) in the **internal** platform database. It neither connects to nor changes Target A.

- [`PROJECT_STATUS.md`](PROJECT_STATUS.md) — Current phase status, implemented vs. planned matrix, test results, known gaps.
- [`DEVELOPMENT_LOG.md`](DEVELOPMENT_LOG.md) — Chronological log of environment checks, commands, and results.
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — Approved 10-layer architecture, ER schema diagram, Phase 2.1 constraints, and safety boundaries.
- [`HANDOVER.md`](HANDOVER.md) — Comprehensive self-contained continuity guide for teammates and future AI coding agents.
