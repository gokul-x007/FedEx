# Handover Guide

## Phase 6B security and submission handover

The application has no authentication/authorization; reviewer identity is self-declared and review is record-only. Running containers were still published on all host interfaces during this review. Source now defaults published ports, including the injector, to loopback, but changes require recreation and loopback is not authentication. Compose includes known local-only password defaults that must be replaced for any non-disposable deployment. Use a trusted local demo environment and do not claim production readiness.

The new worker probe reports stale progress, failed scans and unresolved target failures through Docker health; it is not exposed in backend health and is not proof of detection completeness. The bridge bounds telemetry/dependency response bodies and frontend reads now time out. These source changes have not been deployed. Rebuilding/restarting the worker can modify internal incident/evidence records as part of normal detection. See README for deployment and safe GET-only checks.

Non-destructive backend regression **100 passed, 2 skipped**, plus one standalone test; focused worker/bridge checks **15 passed**; frontend **29 passed**, TypeScript and build passed. Database/ingestion modules with destructive fixtures were not run, and no live provider, mutation or fault injection was used. Desktop/mobile browser verification remains outstanding because browser automation was unavailable.

## Phase 6A automatic detection handover

The Phase 6A `detection-worker` scans committed internal telemetry in bounded batches and invokes the existing deterministic detector with the same target lock used by manual POST detection. It skips unchanged relevant telemetry, isolates failures by target, and rescans after restart; it never contacts investigated targets or LLM providers. Defaults and safe deployment commands are in README. The worker requires internal schema revision `0002_integrity_hardening`. See the Phase 6B handover above for current health-probe and deployment status; monitor logs and remember the detector's 5,000-event window and scan latency across batches.

Backend regression **110 passed, 2 skipped, 1 deselected**; frontend **27 passed**, TypeScript and production build passed. The destructive migration downgrade test was excluded, and the skipped opt-in tests were not run. Existing eight containers were healthy and the development database remained at revision 0002. Deploying the worker can create/update internal incidents from existing telemetry. Verify health and incident GETs after deployment; do not infer live abnormal detection or recovery from these isolated tests.

## Phase 5E readability and reliability handover

Important copy, identifiers, forms and review content use larger readable styles and wrap on narrow screens. Investigation telemetry is filtered and paged 25 at a time. Failed reads can be retried without writes. If a decision result is uncertain, the current report must be successfully reloaded before resubmission; approvals remain record-only and reviewer identity unverified. Type check, 27 frontend tests and build passed, with GET-only live fixture verification. Browser and responsive visual verification at 100% zoom are still required; the changes have not been deployed in this session. Use the README deployment command and avoid mutation buttons during read-only verification.

## Phase 5D redesign handover

Incident details now use persistent Overview, Investigation and Report & review sections; investigation and report subnavigation progressively disclose the existing evidence and review functionality. The overview severity mix uses only API-returned incident records. Explicit internal write actions, non-execution review and self-declared reviewer safeguards remain. Type check, build and 22 tests passed, and both fixtures were checked with live GET-only requests through Vite. This source was not deployed or visually inspected in this session. Deploy using the README command and manually inspect desktop, tablet and mobile layout, keyboard focus, filters, snapshot selection and record-only review messaging without triggering mutations.

## Phase 5C reporting and human review handover

The report section in incident detail reads report history, supports explicit generation from the latest investigation, and shows report-specific recommendations and reviews. Review uses a self-declared reviewer, optional reason and confirmation; a conflicting decision reloads persisted state. Review is immutable and record-only, with no target execution or operational authorization. Generic validation/rollback plans require operator assessment. Type check, build and 18 tests passed; both existing report fixtures were verified by GET only. The new frontend source was not deployed or visually checked in this session. Rebuild the frontend, inspect desktop and mobile, then complete the final hackathon demo and submission checks.

## Phase 5B investigation handover

Incident detail retrieves current and historical snapshots via GET and provides explicit start/refresh actions. The UI shows recorded stages, hypothesis scores and evidence references, telemetry, dependencies, causal chain, recovery and provider status; scores are uncalibrated heuristics. The API does not provide an evidence-ID-to-telemetry-ID mapping. Old limitation messages are retained as historical text. Explicit POSTs may use the configured provider; normal page loading does not. Type check and build passed, 10 frontend tests passed, and the two requested live snapshots were confirmed through GET only. Browser desktop/mobile inspection is still needed. Phase 5C reporting/approval UI remains outstanding.

## Phase 5A handover

The frontend now monitors real health and the latest 500 incidents using GET-only API requests through the Vite proxy. The incident register supports search, severity/status filters, sorting and detail navigation. The existing API does not expose target/service health or telemetry lists; service identifiers are shown where available. Polling is every 30 seconds, avoids overlap and does not start detection, investigation, reports or provider calls. Start and verification commands are in README. Type checking and production build passed; 4 frontend tests passed; live proxy integration returned six incidents. Desktop/mobile browser rendering remains unverified because the browser automation host was unavailable. Phase 5B investigation and Phase 5C reporting/approval UI are not implemented.

## Phase 4C handover — 2026-12-22

Phase 4C source adds snapshot-bound reports, deterministic recommendations and record-only human approval. Report and recommendation routes and sample request bodies are in README. Report generation validates evidence ownership and makes no LLM calls. Approval uses the existing `approval_decisions` table and never executes target operations; reviewer identity is self-declared. The existing schema is unchanged. Report versions preserve snapshot history; new recommendations do not inherit prior approval.

Complete backend verification: **104 passed, 2 skipped, 1 warning in 48.33s**. The existing eight containers were healthy and network isolation was intact, but Phase 4C source was not deployed to those containers in this task. User-reported earlier provider verification included Gemini/Groq live adapters and Gemini end-to-end, with one provider attempt and inconclusive output; these cloud checks were not rerun. Groq end-to-end and live budget exhaustion remain unverified. Refer to DEVELOPMENT_LOG for the reported values and README for safe example provider configuration.

## Phase 4B completion handover — 2026-12-22

The final deployed source supports optional `LLM_PROVIDER=none|groq|gemini`. Set the chosen provider's `{GROQ,GEMINI}_API_KEY` and `{GROQ,GEMINI}_MODEL`; optional per-provider `TIMEOUT_SECONDS` and `MAX_TOKENS` variables bound calls. `LLM_DAILY_REQUEST_BUDGET` and `LLM_DAILY_TOKEN_BUDGET` set persistent audit-backed UTC-day reservation budgets, defaulting to 10 and 40,000. Each call reserves 4,096 plus its output cap; this is not a billing guarantee. Raw telemetry is not sent, evidence IDs and candidate categories are validated, and provider prose is discarded. Deterministic fallback is active because neither provider is configured. Live provider verification remains pending.

The previous opt-in simulator run passed in 53.73s and its two incidents are closed. Final deployed source refreshed health incident `59c1df2f-a2dc-4c0e-bc93-fb311086e0e1` as run `5d5a977b-dcf9-4b97-81ed-1a63f3d366f2`, with capacity-pressure confidence 0.70 and availability alternative 0.35. The chain cites telemetry `f7530ca5-793b-4b77-a1de-80c7428bff93` and `d05f925b-ae1f-4897-9cea-9cbb0de97150`, and dependency observation `011fc055-71f9-4249-aa96-0ef6eee7dac8`. Confidence is an uncalibrated heuristic, not proof of cause. Focused suite **37 passed in 6.01s**; complete backend **96 passed, 2 skipped in 66.73s**, each with one existing warning. The live simulator harness was not rerun after the final nearest-observation refinement.

## Phase 4B final integration update

Timestamped dependency observations are stored as internal audit rows once per edge per UTC minute while preserving the original edge timestamp. Investigations use bounded observations in the incident window without assuming continuous dependency existence. Optional Groq configuration is `LLM_PROVIDER=groq`, `GROQ_API_KEY`, `GROQ_MODEL`, and optional `GROQ_TIMEOUT_SECONDS` / `GROQ_MAX_TOKENS`. It receives only deterministic categories, supporting evidence IDs and status. Structured IDs are checked, while generated prose remains untrusted advisory and cannot alter deterministic scores or diagnosis. No Groq credentials or model are configured in the live deployment, so live provider verification remains pending.

Focused investigation/provider/collection tests **26 passed in 5.32s**; full backend **85 passed, 2 skipped in 49.96s**, with one Starlette/httpx warning. The opt-in local simulator retry passed **1 test in 61.04s**. Investigation `4e0c4783-11aa-4dc7-995f-7ce0220a84f7` returned inconclusive with two 0.35 hypotheses, 24 capacity and 15 availability supporting evidence IDs, no contradictions and no causal chain. Health incident `68745071-0731-4e77-a908-c10605e1de6f` and metric incident `4c4dbbc8-d9b1-40c3-a673-0933281d70c7` closed following healthy telemetry. Initial live attempts and cleanup are recorded in DEVELOPMENT_LOG. All eight containers healthy with network isolation verified.

## Target A integration deployment (2026-12-21)

Backend, collector and bridge were rebuilt with shared validated database/pool capacity normalization and a fixed dependency GET path. All eight services were healthy, backend/collector were platform-only, and the bridge was dual-homed. The collector stored one `simulator_configuration` API → database edge at `12:53:01 UTC` and a fresh database connection metric of 2/20 at `12:53:07 UTC`. Repeated collection kept one edge with its first timestamp. Focused tests **41 passed in 43.54s**; full backend **80 passed, 2 skipped in 43.51s**, each with one existing warning.

The old recovered incident's refreshed run `c4d00f0a-14f4-4ac3-8526-6a8375504611` remains inconclusive: the edge was observed after the incident window, and generic acquisition failures do not establish capacity exhaustion. Do not backdate the edge. Because the existing edge uniqueness constraint preserves only the first observation timestamp, ongoing repeated observations are not yet retained as a historical time series. Rule-versioned refresh fingerprints allow updated evaluation rules to re-evaluate a prior snapshot.

## Phase 4B evidence hardening handover

Final verification after the time-windowed dependency change: focused investigation **6 passed, 1 warning in 5.87s**; complete backend **75 passed, 2 skipped, 1 warning in 47.39s**. Skips are opt-in live simulator tests.

Source now supports `POST /api/v1/incidents/{id}/investigation?refresh=true` and `GET /api/v1/incidents/{id}/investigation/history`. Refresh reuses the latest result if selected telemetry and dependency IDs are unchanged; changed evidence creates an auditable new run with distinct hypotheses. Five telemetry types each have a 100-event proximity budget. The causal chain explicitly distinguishes observed utilization from inferred relationships, requiring same-service evidence or a persisted directed dependency within the investigation window.

The recovered incident's latest run `a63d652f-3562-4e07-93e8-65d6db37062d` is inconclusive, with no causal chain. API logs report acquisition failure without a capacity-specific error message; `pg_active_connections`/`max_connections` belongs to the database service, but no dependency edge exists and that metric name differs from the evaluator's supported threshold rule. Independent causal evidence remains missing. Incident history and closed status were preserved. The running backend has not been rebuilt with the new Phase 4B source.

## Phase 4B investigation handover

The new investigation endpoint starts or retrieves a single persisted snapshot per incident using internal telemetry only. `POST /api/v1/incidents/{id}/investigation` starts it; `GET` retrieves it. The snapshot stores audit stages, timeline, dependencies, hypotheses and evidence. Repeated requests return the same snapshot. The deterministic evaluator and MVP confidence formula are documented in README; the LLM provider protocol has no implementation. Current limits include 500 telemetry records, a 15-minute window, 100 edges, service discovery from incident-linked evidence, no refresh and no asserted causal chain without stronger support.

Focused verification after the final isolation adjustment: **3 passed, 1 warning in 2.24s**. Full backend before that adjustment: **72 passed, 2 skipped, 1 warning in 48.80s**. Development incident `c69ce881-1f5f-458e-8c88-354b38ed7047` was investigated without contacting the simulator. It remained closed and produced an inconclusive snapshot, with availability confidence 0.35 and three supporting health observations. Phase 4C remains pending.

## Phase 4A live verification (2026-12-21)

The opt-in operator-side simulator harness passed in 45.22s. Healthy baseline produced no new incidents. Existing connection exhaustion produced a degraded service-health observation and one `high` `service_health` incident (`c69ce881-1f5f-458e-8c88-354b38ed7047`) with four telemetry-linked evidence records. Repeated detection created no duplicate. Fresh healthy telemetry closed the incident, preserving all four evidence records. Cleanup released the simulator connections. Eight services were healthy and platform/target network isolation remained intact. Live critical severity and sustained metric detection were not independently demonstrated in this run.

## Deployed Phase 4A update (2026-12-21)

The development database was migrated to `0002_integrity_hardening` after all nine read-only preflight checks returned zero. `alembic check` found no pending operations. The backend and collector were rebuilt and all eight services were healthy. Fresh health telemetry included 11 valid statuses while 830 historical records retained missing statuses. Two detection calls returned zero findings and no incidents. Live abnormal classification, evidence, detail and recovery remain unverified until suitable naturally occurring signals exist. Earlier deployment-gate instructions below are historical.

The verified custom backup is `C:\Users\gokul\NexoraBackups\platform_internal_20261221_pre0002.dump` with SHA-256 `4080b4a440b66cdb771f9ef11bc9e9dffbba76ed3c3b62791f2db32de1819927`. Its archive listing and full `pg_restore -f /dev/null` read succeeded. For an explicitly authorized recovery, stop writers, verify the backup and target, copy the archive into PostgreSQL, restore it with `pg_restore` into a separately created empty recovery database, and validate the restored data before deciding on any replacement of development. Never restore over a populated database without an approved recovery plan.

## Current Phase 4A handover (2026-12-21)

This snapshot supersedes the older phase snapshots below. Phase 4A detection and classification are verified against the dedicated `platform_test_phase4a_0002` database at revision `0002_integrity_hardening`. Focused tests: **19 passed, 1 warning in 38.49s**. Full backend: **69 passed, 1 skipped, 1 warning in 45.23s**. The opt-in live test invokes the isolated simulator injector and was skipped for this read-only verification. The warning is the existing Starlette/httpx deprecation.

The incident endpoints are `POST /api/v1/incidents/detect`, `GET /api/v1/incidents`, and `GET /api/v1/incidents/{incident_id}`. Detection uses persisted telemetry, latest 5,000 records, health and connection-error correlation, metric-specific severity and recovery, stable condition identities, advisory locking and source-linked evidence. Connection capacity high/critical thresholds are 90%/95%; error ratio thresholds are 0.05/0.10. These configurable MVP defaults require three consecutive breaches within five minutes to detect a metric condition and three consecutive samples below its high threshold within five minutes to resolve it. Health recovery uses a healthy observation. Standalone log recovery and evidence outside the selected window are limitations.

**Deployment gate:** `platform_internal` is still at `0001_initial_schema`. Read-only inspection returned zero violations for all nine `0002` preflight checks, with 800/800 legacy health events missing normalized `health_status`. Existing ORM evidence operations require `0002`; do not apply it to development without explicit approval. After approval, recheck preflight, take the appropriate database backup, apply the existing revision to the internal database only, deploy the updated backend, and collect new normalized health telemetry. No historical status should be fabricated. Phase 4B/4C require their own phase authorization. Preserve the bridge-only dual-network topology and read-only target access.

This document is a **self-contained handover** for a teammate or AI coding agent continuing the **FedEx × IITM SMART Center Incident Intelligence Platform (Team Nexora)** without access to prior conversations.

---

## 1. Historical Phase 3 Executive Snapshot

- **Repository root:** `C:\FedEx\incident-platform\` (inside git repo `C:\FedEx`). **Never** place project files directly in `C:\FedEx\`.
- **Product naming:** Code, API responses, and UI currently use neutral placeholder `"the platform"` (Team: `Nexora`). Do **not** rename code/API/UI unless the user explicitly approves.
- **Git state:**
  - Branch: `main`, tracking `origin/main` (`https://github.com/gokul-x007/FedEx.git`).
  - **Committed & pushed / local:** `2cb5422` (Phase 1), `32edc51` (Vitest), `242d93e` (Frontend rebuild docs), `b2a0b07` (Phase 2), `53028b1` (Phase 3A: telemetry ingestion API).
  - **Phase 3B (Target A simulator, `target-a-postgres`, isolated `failure-injector`) is implemented in the working tree, uncommitted and unpushed.**
- **Migration state (critical — do not confuse these three states):**
  - **Host repository head (`alembic heads`):** `0002_integrity_hardening` (revises `0001_initial_schema`).
  - **Live internal DB `platform_internal` (owner/role `platform_dev`):** **`0001_initial_schema`** — migration `0002` has **NOT** been applied.
  - **Running `platform-backend` Docker container:** `alembic heads` → `0002_integrity_hardening (head)`, `alembic current` → `0001_initial_schema`.
- **Test state:**
  - **Backend (`.\.venv\Scripts\python.exe -m pytest`):** **`39 passed, 0 failed, 0 skipped, 1 warning in 7.13s`** (`9` DB/migration, `7` health, `14` telemetry contracts, `9` ingestion API including streaming byte-limit check).
  - **Target A Simulator (`.\.venv\Scripts\python.exe -m pytest simulators/shop-api/tests/test_shop_api.py`):** **`5 passed, 0 failed, 0 skipped, 1 warning in 1.93s`**.
  - **Frontend (`platform-frontend` container):** `tsc --noEmit` exit `0`, `npm test` **`2 passed`** (`vitest v5.1.2`).
  - `platform_internal` remains untouched at `0001_initial_schema`.
- **Phase gate:** **Phase 3B is complete and verified (uncommitted). Phase 3C (read-only target adapters, safety guard, Target B) has NOT started.** Do not implement Phase 3C without explicit user approval.

---

## 2. Project Architecture & Safety Boundaries

Target 10-layer architecture (details in [`ARCHITECTURE.md`](ARCHITECTURE.md)):

1. Target systems (Phase 3 — placeholder dirs only; Target A shop API + Postgres first, Target B second, isolated failure injector outside platform control)
2. Read-only adapters & safety guard (Phase 3 — empty `app/adapters/`, `app/audit/`; DB `audit_events` model ready)
3. Universal telemetry contracts (Phase 2 — **implemented**, `app/models/telemetry.py`)
4. Anomaly detection (Phase 4A — implemented in `app/detection/engine.py`, see current handover above)
5. Dependency discovery with NetworkX (Phase 4 — empty `app/graph/`; `dependency_edges` DB table ready)
6. LangGraph deterministic investigation workflow (Phase 5 — empty `app/investigation/`)
7. What-if verification & deterministic confidence engine (Phase 5 — empty `app/confidence/`; fixed formula `0.30*metric_correlation + 0.25*temporal_order + 0.25*dependency_relation + 0.20*log_trace_evidence`)
8. Diagnosis report (Phase 2/5 — `reports` table & repository ready; generation in Phase 5)
9. Optional Level 2 advisory / approval package (Phase 7 post-approval — `approval_decisions` table & repository ready; record-keeping only)
10. React dashboard (Phase 6 — minimal live `/api/v1/health` shell currently)

### Non-Negotiable Security & Integrity Rules
- **Strictly read-only toward investigated targets:** Never introduce target mutation, generic HTTP request, shell execution, arbitrary SQL, deployment, or remediation interfaces.
- **Internal DB vs. target DB separation:** `platform-postgres` (`platform_internal`) stores **only** the platform's internal state. Internal writes use `scope='platform_internal'` / `category='internal_db_write'`.
- **Ground-truth isolation:** Never add ground-truth label columns (`ground_truth`, `true_cause`, `expected_cause`, `expected_label`, `scenario_label`) to live tables or repositories (enforced by `test_ground_truth_labels_are_isolated_from_schema_and_repos`).
- **Secret hygiene:** `Settings` wraps `database_url` and `azure_openai_api_key` in `SecretStr`. Never log DSNs/credentials. Telemetry contracts recursively reject secret-bearing keys in `labels` and `payload`.
- **LLM isolation:** Default `LLM_PROVIDER=none`. Optional Ollama/Azure OpenAI providers (Phase 5) may only explain completed deterministic results — never select diagnoses, alter evidence IDs, assign confidence, override `inconclusive`, or call tools.
- **Evidence honesty:** Never fabricate telemetry, audit records, or test results. Clearly label simulator telemetry with `is_simulated=True`. Never claim a command or test passed unless actually executed.

---

## 3. Verified Technology Versions

| Layer | Technology / Package | Exact Version |
| :--- | :--- | :--- |
| Host Python | Python | `3.13.15` (venv at `backend/.venv`, pip `26.3.1`) |
| Backend API | `fastapi` / `starlette` / `uvicorn` | `0.168.3` / `1.11.1` / `0.58.0` |
| Contracts / Config | `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.4` |
| ORM / Migrations / Driver | `SQLAlchemy` / `alembic` / `psycopg` + `psycopg-binary` | `2.0.59` / `1.20.1` / `3.3.10` |
| Backend Tests | `pytest` / `httpx` | `9.2.0` / `0.29.0` |
| Database | PostgreSQL (Docker) | `postgres:16-alpine` (PostgreSQL `16.16`) |
| Host Node / npm | Node.js / `npm.cmd` | `v24.19.0` / `11.17.0` |
| Frontend Core | `react` / `react-dom` / `typescript` / `vite` | `^19.0.0` / `^19.0.0` / `^5.7.3` / `^6.1.0` (`6.4.6` resolved) |
| Frontend Styling / Tests | `tailwindcss` / `vitest` | `^4.0.0` / `^5.1.2` (`5.1.2` resolved, `0` npm audit vulnerabilities) |
| Containers | Docker / Docker Compose | `29.10.2` / `v5.8.1` (WSL 2 backend, `linux/x86_64`) |
| Optional LLM | Ollama | Not installed locally (`LLM_PROVIDER=none`) |

---

## 4. Repository Structure

```text
C:\FedEx\incident-platform\
├── .dockerignore              # Excludes .git, .env, **/.venv, **/__pycache__, **/.pytest_cache, backend/build, **/node_modules, **/dist, **/*.log, postgres_data
├── .env.example               # Template only (no .env file exists on disk)
├── .gitignore                 # Excludes .env*, *.pem, *.key, venvs, caches, *.egg-info/, backend/build/, node_modules/, dist/, coverage/, *.tsbuildinfo, *.log, postgres_data/
├── docker-compose.yml         # Services: postgres (:5432), backend (:8000), frontend (:5173)
├── README.md                  # Setup, migration, and verification instructions
├── PROJECT_STATUS.md          # Phase status, implemented/planned matrix, known gaps
├── DEVELOPMENT_LOG.md         # Chronological log of inspections, changes, and results
├── ARCHITECTURE.md            # 10-layer architecture, ER diagram, Phase 2.1 constraints
├── HANDOVER.md                # This self-contained handover document
├── docker/
│   ├── backend.Dockerfile     # python:3.13-slim (copies pyproject.toml, alembic.ini, alembic/, app/)
│   └── frontend.Dockerfile    # node:22-alpine (Vite dev server on :5173)
├── backend/
│   ├── pyproject.toml         # Phase 2 deps + dev extras (pytest, httpx)
│   ├── alembic.ini            # path_separator = os; version_path_separator = os
│   ├── alembic/
│   │   ├── env.py             # Reads ALEMBIC_DATABASE_URL, config attribute override, or Settings.database_url
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── 0001_initial_schema_initial_phase_2_schema.py
│   │       └── 0002_integrity_hardening_phase_2_1.py
│   ├── build/                 # Generated setuptools output (19 files) — PRESERVED, ignored in git & docker
│   ├── app/
│   │   ├── main.py            # FastAPI app (phase=2, lifespan engine disposal, CORS, X-Request-ID, GET /api/v1/health)
│   │   ├── core/config.py     # Settings (SecretStr for database_url & azure_openai_api_key; public_summary())
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── telemetry.py   # 6 discriminated Pydantic v2 contracts + UTC & secret-key validators
│   │   ├── db/
│   │   │   ├── __init__.py    # Exports Base, models, repos, RecordNotFoundError, session helpers (missing RelationshipIntegrityError)
│   │   │   ├── base.py        # DeclarativeBase + NAMING_CONVENTION + TimestampMixin
│   │   │   ├── session.py     # Pooled engine, get_db_session(), check_database_connectivity(), dispose_engine()
│   │   │   ├── models.py      # 10 ORM models with Phase 2.1 composite UQs/FKs, target_id, CHECK constraints
│   │   │   └── repositories.py# 10 parameterized repos + RecordNotFoundError + RelationshipIntegrityError
│   │   └── adapters/, api/, audit/, confidence/, detection/, graph/, investigation/, llm/  # Empty Phase 3–5 skeletons
│   └── tests/
│       ├── test_health.py               # 7 tests (explicit database_url=None on non-DB tests)
│       ├── test_telemetry_contracts.py  # 14 tests
│       └── test_database_and_models.py  # 8 tests (disposable DB platform_test_phase2)
├── frontend/
│   ├── package.json, package-lock.json, vite.config.ts, tsconfig.json, index.html
│   └── src/
│       ├── App.tsx, index.css, main.tsx, vite-env.d.ts
│       └── tests/ (setup.ts, App.test.tsx — 2 tests)
├── simulators/ (shop-api/, website-api/, database/ — .gitkeep only)
├── failure-injector/ (.gitkeep only)
└── docs/ (.gitkeep only)
```

---

## 5. Exact Git Status Snapshot (Before Next Action)

- **Branch:** `main` == `origin/main` (`242d93e`)
- **Modified tracked files (11):**
  `ARCHITECTURE.md`, `DEVELOPMENT_LOG.md`, `HANDOVER.md`, `PROJECT_STATUS.md`, `README.md`, `backend/app/db/__init__.py`, `backend/app/main.py`, `backend/app/models/__init__.py`, `backend/pyproject.toml`, `backend/tests/test_health.py`, `docker/backend.Dockerfile`
- **Untracked files/dirs (9 after ignoring `backend/build/`):**
  `backend/alembic.ini`, `backend/alembic/`, `backend/app/db/base.py`, `backend/app/db/models.py`, `backend/app/db/repositories.py`, `backend/app/db/session.py`, `backend/app/models/telemetry.py`, `backend/tests/test_database_and_models.py`, `backend/tests/test_telemetry_contracts.py`
- **Ignored generated directory:** `backend/build/` (19 files preserved on disk; excluded by `.gitignore` and `.dockerignore`).

---

## 6. Windows / PowerShell Gotchas

1. **Docker Desktop PATH:** Installed per-user at `C:\Users\gokul\AppData\Local\Programs\DockerDesktop\resources\bin` (User PATH only). If `docker` is unrecognized, prepend it:
   ```powershell
   $env:Path = "C:\Users\gokul\AppData\Local\Programs\DockerDesktop\resources\bin;$env:Path"
   ```
2. **Windows Application Control blocks `backend\.venv\Scripts\pip.exe`:** Always invoke Python tools via the interpreter:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install ...
   .\.venv\Scripts\python.exe -m pytest
   .\.venv\Scripts\python.exe -m alembic ...
   ```
3. **PowerShell blocks `npm.ps1`:** Always use `npm.cmd` and `npx.cmd`.
4. **Git author email note:** `2cb5422` and `32edc51` used `gokulchitra2007@gmil.com`; `242d93e` used `gokulchitra2007@gmail.com`. Do not rewrite pushed history.
5. **External pytest warning:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` Non-blocking.

---

## 7. Operational & Testing Commands

### Docker Compose (from `C:\FedEx\incident-platform`)
```powershell
docker compose ps
docker compose logs --tail=20 postgres backend frontend
docker compose config

# Read-only DB & container migration checks
docker exec platform-postgres psql -U platform_dev -d platform_internal -c "\l"
docker exec platform-postgres psql -U platform_dev -d platform_internal -c "\dt"
docker exec platform-postgres psql -U platform_dev -d platform_internal -c "SELECT * FROM alembic_version;"
docker exec platform-backend alembic current
docker exec platform-backend alembic heads
docker exec platform-backend ls -la /app/backend/alembic/versions

# Rebuild backend ONLY when explicitly approved (brings container from 0001 -> 0002):
# docker compose build backend
# docker compose up -d --no-deps backend
```

### Live Health Checks
```powershell
Invoke-WebRequest http://localhost:8000/api/v1/health -UseBasicParsing
Invoke-WebRequest http://localhost:5173/ -UseBasicParsing
Invoke-WebRequest http://localhost:5173/api/v1/health -UseBasicParsing
```
Expected `/api/v1/health`: HTTP `200`, `phase: 2`, `status: "ok"`, `platform: "the platform"`, `llm_provider: "none"`, `database_status: "connected"`.

### Backend Tests & Migrations (from `C:\FedEx\incident-platform\backend`)
```powershell
# Safe read-only checks
.\.venv\Scripts\python.exe -m pytest --collect-only -q
.\.venv\Scripts\python.exe -m alembic heads

# Full integration suite (creates & drops disposable DB platform_test_phase2 on localhost:5432)
.\.venv\Scripts\python.exe -m pytest

# Host DB migration status (read-only)
$env:ALEMBIC_DATABASE_URL = "postgresql+psycopg://platform_dev:change_me_local_dev_only@localhost:5432/platform_internal"
.\.venv\Scripts\python.exe -m alembic current
```

### Frontend Checks (from `C:\FedEx\incident-platform\frontend`)
```powershell
npx.cmd tsc --noEmit
npm.cmd run build
npm.cmd test
npm.cmd audit
```

---

## 8. Outstanding Gaps & Recommended Next Steps (Require Explicit User Approval)

### A. Before Starting Phase 3 (Finish Phase 2 / 2.1)
1. **Add migration `0002` preflight regression test** in `backend/tests/test_database_and_models.py`: upgrade a disposable DB to `0001_initial_schema`, seed inconsistent legacy rows (e.g., cross-target `telemetry_events` or invalid incident window), assert `command.upgrade(cfg, "0002_integrity_hardening")` raises/aborts before DDL, and confirm the legacy rows and `0001` revision are preserved intact.
2. **Export `RelationshipIntegrityError`** from `backend/app/db/__init__.py` (`__all__`) alongside `RecordNotFoundError`.
3. **Rebuild `platform-backend` Docker image** (and recreate only `backend`) so the container contains `0002_integrity_hardening` and Phase 2.1 code.
4. **Re-run backend pytest suite** (expect all tests green; record exact count and output).
5. **Apply `0002_integrity_hardening` to `platform_internal`** only after explicit approval, then verify `alembic current` (`0002_integrity_hardening (head)`) and `alembic check` (`No new upgrade operations detected.`).
6. **Commit Phase 2 / 2.1 locally** (and push only when explicitly approved).
7. **Confirm naming:** whether to keep `"the platform"` or formally rename to `Nexora`.

### B. Phase 3 — Simulators & Read-Only Adapters (Do Not Start Without Approval)
1. Prioritize **Target A** (shop API + separate PostgreSQL simulator DB) with Prometheus-compatible metrics, structured logs, OpenTelemetry traces, heartbeats, and change events.
2. Implement **database connection exhaustion** scenario first.
3. Build an operationally **isolated failure injector** (no platform routes, credentials, or network access to injector controls).
4. Implement pluggable read-only adapters (`read_metrics`, `read_logs`, `read_traces`, `read_change_events`, `read_heartbeats`, `read_service_health`) and a fail-closed safety guard logging to `audit_events`.
5. Validate normal traffic, external fault injection, blocked write attempts, and audit separation before implementing Target B (website + API).

---

## 9. Hard Rules for the Next Agent

### Phase 3C handover

Phase 3D gap closure is complete in the uncommitted working tree: strict destination allowlists, streamed response bounds, collector audit/status, process healthcheck, actual container DNS-negative checks, and the automated normal -> exhaustion -> recovery E2E test are present.

Verification is complete: Docker backend tests **45 passed**, simulator tests **5 passed**, frontend Vitest **2 passed**, and container TypeScript/build checks passed. The idempotent bootstrap was executed twice and retained exactly one Target A record with two services. Normal -> manual exhaustion -> recovery collection is verified.

The uncommitted Phase 3C work adds `telemetry-bridge/`, `docker/telemetry-bridge.Dockerfile`, `backend/app/adapters/target_a.py`, `backend/app/collection.py`, and collection tests. Do not attach `backend` or `telemetry-collector` to `target_a_net`; only the bridge has both networks. Do not expose the failure injector through the bridge. Before declaring completion, run the suites using the project venv or Docker Desktop, seed/register Target A and its two fixed service UUIDs in the platform internal DB, then demonstrate normal -> manually injected exhaustion -> manual recovery.

- Do **not** delete `backend/build/` unless the user asks.
- Do **not** modify pushed commits (`2cb5422`, `32edc51`, `242d93e`).
- Do **not** apply migration `0002` to `platform_internal` or rebuild containers without approval.
- Do **not** start Phase 3 until Phase 2 / 2.1 is explicitly closed and approved.
- Keep `README.md`, `ARCHITECTURE.md`, `PROJECT_STATUS.md`, `DEVELOPMENT_LOG.md`, and `HANDOVER.md` synchronized with actual verified state at every gate.
