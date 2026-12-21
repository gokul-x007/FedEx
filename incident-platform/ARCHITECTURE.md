# Architecture

> Phase 4A live verification, 2026-12-21: the operator-only test harness exercised the existing isolated simulator exhaustion scenario. One high-severity `service_health` incident retained four source-linked evidence records and closed on healthy telemetry. Backend and collector remained platform-only; the telemetry bridge remained dual-homed.

> Deployment update, 2026-12-21: the internal development database is at `0002_integrity_hardening`, with Alembic check clean. Backend and collector were rebuilt from workspace code. The network topology remains unchanged. Historical revision statements below document earlier snapshots.

## Overview

**the platform** (FedEx × IITM SMART Center Incident Intelligence Platform, Team Nexora) is a read-only, system-agnostic, evidence-driven incident root cause analysis platform. It operates deterministically without an LLM; optional LLM providers (Ollama or Azure OpenAI) are restricted strictly to natural-language explanation of completed deterministic results.

> **Naming note:** Code, API responses, and UI currently use `"the platform"` as a neutral placeholder pending explicit confirmation to rename them to `Nexora`.

## Approved 10-Layer Architecture

| Layer | Responsibility | Phase | Current State (Phase 2.1 in working tree) |
| :--- | :--- | :--- | :--- |
| 1. Target systems | Disposable simulators: Target A (shop API + PostgreSQL, first priority) and Target B (website + API, secondary). Separate failure injector outside platform control. | Phase 3B | **Target A + isolated injector implemented** (`simulators/shop-api`, `simulators/database`, `failure-injector`); Target B pending |
| 2. Read-only adapters & safety guard | Named read-only operations (`read_metrics`, `read_logs`, `read_traces`, `read_change_events`, `read_heartbeats`, `read_service_health`), strict allowlist, timeouts, bounded sizes, fail-closed audit logging. No write/exec/SQL/shell methods. | Phase 3C | Empty `app/adapters/`, `app/audit/` (`audit_events` DB table ready) |
| 3. Universal telemetry model | Pydantic v2 contracts (`metric`, `log`, `trace`, `heartbeat`, `service_health`, `change`) with provenance, UTC timezone-aware timestamps, finite numeric metrics, secret-key rejection. | Phase 2 | **Implemented** (`app/models/telemetry.py`) |
| 4. Anomaly detection | Deterministic health, sustained metric and repeated connection-error rules over persisted telemetry. | Phase 4A | Implemented and verified on isolated revision `0002`; advanced baselines and missing-signal detection deferred. |
| 5. Dependency discovery | NetworkX directed graph built primarily from OpenTelemetry trace spans with explicit simulator-config fallback and edge provenance. | Phase 4 | Empty `app/graph/` (`dependency_edges` DB table ready) |
| 6. Investigation workflow | LangGraph deterministic workflow: Investigator → Correlator → Candidate Generator → What-If Verifier → Challenger. | Phase 5 | Empty `app/investigation/` |
| 7. What-if verification & confidence engine | Fixed weighted formula (`0.30*metric_correlation + 0.25*temporal_order + 0.25*dependency_relation + 0.20*log_trace_evidence`), documented 0–1 rubrics, calibration metadata, abstention (`inconclusive`). | Phase 5 | Empty `app/confidence/` |
| 8. Diagnosis report | Persisted structured report with supporting/contradicting evidence IDs, alternatives ruled out, timeline, blast radius, formula/calibration versions, simulated-vs-live label, optional LLM explanation metadata. | Phase 2 / 5 | `reports` table & repository ready; generation in Phase 5 |
| 9. Optional Level 2 advisory package | Remediation recommendations, risk/impact, validation, rollback, human approval decision recording only (never executes changes). | Phase 7 (post-approval) | `approval_decisions` table & repository ready; API/UI deferred |
| 10. React dashboard | Incident list, timeline replay, Cytoscape.js graph, report/evidence views, score breakdown, read-only audit proof panel. | Phase 6 | Minimal live `/api/v1/health` shell |

## Current Runtime Topology vs. Repository State

```mermaid
flowchart LR
    subgraph PlatformNet["platform_internal network"]
        FE["platform-frontend (:5173)"] --> BE["platform-backend (:8000)"]
        BE --> PG["platform-postgres (:5432)\nDB: platform_internal (0001)"]
    end
    subgraph TargetANet["target_a_net network (isolated)"]
        SHOP["target-a-shop-api (:8001)"] --> TPG["target-a-postgres (:5433)\nDB: target_a_shop (max_connections=20)"]
        INJ["target-a-failure-injector (:8090)"] --> TPG
    end
```

- **Network & credential isolation:** `platform-backend` is attached ONLY to `platform_internal` and has zero credentials, routes, or network access to `target-a-failure-injector` or `target-a-postgres`.
- **Host repository migration head:** `0002_integrity_hardening` (revises `0001_initial_schema`).
- **Live `platform_internal` database:** remains at `0001_initial_schema` (`0002` has **not** been applied).
- **Running `platform-backend` container:** rebuilt with Phase 3A (`alembic heads` → `0002_integrity_hardening (head)`, `alembic current` → `0001_initial_schema`).

## Internal Database Schema (10 Tables — Head: `0002_integrity_hardening`)

All tables use UUID primary keys, timezone-aware `created_at` / `updated_at` timestamps, and deterministic constraint/index names managed by Alembic (`0001_initial_schema` → `0002_integrity_hardening`).

```mermaid
erDiagram
    targets ||--o{ services : has
    targets ||--o{ telemetry_events : emits
    targets ||--o{ dependency_edges : maps
    targets ||--o{ incidents : scopes
    targets ||--o{ audit_events : logs
    services ||--o{ telemetry_events : produces
    services ||--o{ dependency_edges : "source / dest"
    incidents ||--o{ hypotheses : investigates
    incidents ||--o{ evidence : collects
    incidents ||--o{ reports : generates
    incidents ||--o{ audit_events : records
    incidents ||--o{ approval_decisions : tracks
    hypotheses ||--o{ evidence : linked_to
    telemetry_events ||--o{ evidence : cited_by
    reports ||--o{ approval_decisions : reviewed_by
```

### Phase 2 Baseline Constraints (`0001_initial_schema`)
- `targets`: unique `slug`; `incidents` use `ON DELETE RESTRICT` to prevent silently wiping historical incidents.
- `services`: unique `(target_id, name)`; `ON DELETE CASCADE` from `targets`.
- `telemetry_events`: unique `event_id` (contract idempotency); CHECK `event_type` (6 valid types); composite indexes `(target_id, event_type, occurred_at)` and `(target_id, service_id, occurred_at)`; `JSONB` for `provenance` and `payload`.
- `dependency_edges`: unique `(target_id, source_service_id, destination_service_id, provenance)`; CHECK prevents self-edges and bounds `confidence` to `[0, 1]`.
- `hypotheses`: unique `(incident_id, title)`; CHECK `status` and `raw_score` in `[0, 1]`.
- `evidence`: CHECK `stance`; `ON DELETE RESTRICT` on `telemetry_event_id` to preserve auditability of cited source events.
- `reports`: unique `(incident_id, version)`; CHECK `version >= 1`, `diagnosis_status IN ('diagnosed', 'inconclusive')`, `confidence_score` in `[0, 1]`.
- `audit_events`: CHECK `scope IN ('target_operation', 'platform_internal')` and CHECK `category` separating `target_read_attempt`, `target_read_success`, `target_read_failure`, `target_write_blocked`, `target_write_success`, and `internal_db_write`.
- `approval_decisions`: CHECK `decision IN ('approved', 'rejected', 'deferred')`; record-keeping only.

### Phase 2.1 Cross-Record Integrity Hardening (`0002_integrity_hardening`)
- **Preflight guard:** `_assert_no_legacy_inconsistencies()` executes a PostgreSQL `DO $$ ... END $$;` block checking 9 invariants before any DDL runs, aborting migration `0002` if legacy rows violate them.
- **Denormalized `target_id` (backfilled, `NOT NULL`, indexed):** added to `hypotheses` (`ix_hypotheses_target_id`) and `evidence` (`ix_evidence_target_id`).
- **Composite unique keys:** `uq_services_id_target_id`, `uq_telemetry_events_id_target_id`, `uq_incidents_id_target_id`, `uq_hypotheses_id_incident_id`, `uq_hypotheses_id_target_id`, `uq_reports_id_incident_id`.
- **11 composite cross-record foreign keys** ensuring all linked entities share the same `target_id` or `incident_id` (using PostgreSQL column-scoped `ON DELETE SET NULL (<col>)` where optional links must nullify only the reference column, not `target_id`/`incident_id`):
  - `telemetry_events.(service_id, target_id)` → `services.(id, target_id)` (`SET NULL (service_id)`)
  - `dependency_edges.(source_service_id, target_id)` → `services.(id, target_id)` (`CASCADE`)
  - `dependency_edges.(destination_service_id, target_id)` → `services.(id, target_id)` (`CASCADE`)
  - `hypotheses.(incident_id, target_id)` → `incidents.(id, target_id)` (`CASCADE`)
  - `hypotheses.(suspected_service_id, target_id)` → `services.(id, target_id)` (`SET NULL (suspected_service_id)`)
  - `evidence.(incident_id, target_id)` → `incidents.(id, target_id)` (`CASCADE`)
  - `evidence.(hypothesis_id, incident_id)` → `hypotheses.(id, incident_id)` (`SET NULL (hypothesis_id)`)
  - `evidence.(telemetry_event_id, target_id)` → `telemetry_events.(id, target_id)` (`RESTRICT`)
  - `reports.(selected_hypothesis_id, incident_id)` → `hypotheses.(id, incident_id)` (`SET NULL (selected_hypothesis_id)`)
  - `audit_events.(incident_id, target_id)` → `incidents.(id, target_id)` (`SET NULL (incident_id)`)
  - `approval_decisions.(report_id, incident_id)` → `reports.(id, incident_id)` (`SET NULL (report_id)`)
- **Additional CHECK constraints:**
  - `incidents`: `valid_window` (`window_end IS NULL OR window_end >= window_start`)
  - `audit_events`: `incident_requires_target` (`incident_id IS NULL OR target_id IS NOT NULL`)
- **ORM & Repository alignment:** `app/db/models.py` specifies explicit `foreign_keys=...` and `passive_deletes=True`; `app/db/repositories.py` validates cross-record ownership and raises `RelationshipIntegrityError` (note: not yet re-exported from `app/db/__init__.py`).

## Non-Negotiable Safety Boundaries

1. **Read-only target boundary:** No target mutation, generic HTTP request, shell execution, arbitrary SQL, deployment, or remediation interface exists anywhere in the platform.
2. **Internal DB vs. target DB separation:** `platform-postgres` (`platform_internal` database, owner `platform_dev`) stores **only** the platform's internal state. Internal writes are recorded under `scope='platform_internal'` / `category='internal_db_write'` and are never conflated with target writes.
3. **Ground-truth isolation:** Zero ground-truth label columns exist in `Base.metadata` or any live table, and zero ground-truth accessors exist on repositories (verified by automated test).
4. **Secret hygiene:** `Settings` wraps `database_url` and `azure_openai_api_key` in `SecretStr`. Engine connectivity errors log only exception class names. Telemetry contracts reject explicit credential keys in labels/payloads.
5. **LLM isolation:** `LLM_PROVIDER=none` is the default. Optional LLM explanation providers remain unimplemented until Phase 5 and will be strictly non-authoritative.
6. **Simulated telemetry labelling:** `TelemetryProvenance.is_simulated` and `telemetry_events.is_simulated` preserve simulated vs. live identity.

## Current API Surface (Phase 4A source)

- `GET /api/v1/health` — Returns `status` (`"ok"` | `"degraded"`), `platform` (`"the platform"`), `phase` (`3`), `request_id` (also in `X-Request-ID`), `llm_provider`, and real `database_status` (`"connected"` | `"not_configured"` | `"unavailable"`).
- `POST /api/v1/telemetry/events` (`app/api/telemetry.py`) — Inbound-only telemetry ingestion accepting a single `TelemetryEvent` or bounded batch `{"events": [...]}` (1–100 events, max 1 MiB). Validates Pydantic contracts, enforces `target_id` / `service_id` ownership, deduplicates idempotent `event_id` replays per target, persists atomically via `TelemetryEventRepository`, records an internal `AuditEvent` (`scope="platform_internal"`, `category="internal_db_write"`), and fails safely with `503` without leaking credentials if the internal DB is unavailable.

- `POST /api/v1/incidents/detect` accepts a target UUID. `GET /api/v1/incidents` lists incidents with validated status/severity/target filters and bounded limit. `GET /api/v1/incidents/{incident_id}` returns classification and lifecycle details.

### Phase 4A detection internals

Detection reads the latest 5,000 persisted events for one target and sorts by occurrence time and record ID. For each service, the engine evaluates health transitions, supported metric series, and repeated connection-capacity log patterns. The explicit correlation rule combines an unhealthy transition and repeated connection-error evidence within five minutes on the same service. Independent metric identities remain separate.

The configurable MVP policy constants are 90% high and 95% critical for `pg_connections_active` relative to positive `pool_max`, and 5% high and 10% critical for `error_rate` and `error_rate_ratio`. Three consecutive samples at or above the high threshold within five minutes establish a breach. The latest sample sets its severity; critical severity is retained during an active incident. The values are engineering defaults for this MVP, not universal industry standards. A metric recovers after three consecutive same-metric samples below its high threshold within five minutes. Health recovery uses an explicit subsequent healthy observation; old connection logs preceding the latest healthy observation are excluded from new findings.

A PostgreSQL transaction advisory lock serializes detection for each target. The existing incident correlation ID string encodes target, service, category, metric hash where applicable, and occurrence; the full metric identity is also recorded in evidence details. Keys use `p4:` with `p4a:` compatibility. Active incidents match by condition without time-based expiration, severity can escalate, duplicate evidence links are avoided, and closed windows remain historical. Ambiguous historical metric keys without identity cannot be automatically resolved. Recovery is represented by status and window end. Standalone log recovery and history outside the bounded event selection remain limitations.

Detection uses the internal database and does not contact targets. The existing read-only bridge/collector topology is unchanged. Verification: 19 focused tests passed; full backend 69 passed and 1 opt-in live test skipped. Revision `0002_integrity_hardening` on the isolated Phase 4A test database aligns evidence ORM writes with database constraints. `platform_internal` remains at `0001_initial_schema`, with zero violations in all nine preflight checks and 800 legacy health events missing normalized status at inspection. Deployment requires explicit approval for `0002` and fresh normalized health telemetry.

## Phase 3C collection bridge

Phase 3D hardening fixes the only permitted bridge destination to Target A's Shop API observability endpoint and fixes collector ingestion to the Phase 3A endpoint. Destination configuration outside these exact host/port/path combinations fails at startup.

`target-a-telemetry-bridge` is a deliberately narrow dual-homed proxy: on `target_a_net` it can GET only the Shop API observability feed; on `platform_internal` it publishes six fixed GET resources. `platform-backend` and `platform-telemetry-collector` attach only to `platform_internal`. The collector has no database session and submits validated, bounded batches solely to the existing inbound ingestion API.
