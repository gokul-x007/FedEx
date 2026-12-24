# Architecture

## Phase 6B security and reliability

The worker publishes an atomic, local progress marker after scans and individual targets. Docker's new probe reports failed scans, unresolved target errors or stale progress as unhealthy; a target must succeed on a later pass to clear its recorded failure. The first complete target sweep must finish before the probe reports healthy; a large registry can remain in the starting state beyond Docker's start period. Intentional disablement is separately represented. The marker does not query targets or contain telemetry; it is not an authenticated readiness API or proof that every signal was detected. A failed target deleted from the registry may require a worker restart to clear the degraded state.

The bridge streams both fixed GET-only upstream responses with a 512,000-byte cap. Frontend reads have a 12-second abort timeout. Compose defaults all host-published demo ports, including the simulator injector, to loopback with explicit bind overrides. There is still no application authentication or authorization, and local processes can access these services. No network attachment, schema, provider scoring or review semantics changed. The source changes are not deployed in this review.

## Phase 6A automatic detection

`app.detection.worker` is a separate Compose process attached only to `platform_internal`. It keyset-pages registered target IDs, fingerprints committed relevant internal telemetry with a count and latest creation time, and calls the same `detect_for_target` used by the manual endpoint when a fingerprint changes. Each target uses its own bounded PostgreSQL transaction and the detector's existing per-target advisory lock; failures roll back and are retried in a later pass. Fingerprints update only after commit. The cache is bounded, process-local and reconstructed after restart. Configurable interval, batch size and SQL/lock timeout bound individual work; the loop waits interruptibly between passes. It neither calls target systems nor invokes the investigation/provider path.

The existing detector's latest-5,000-event bound still applies. Fingerprint counting is proportional to stored relevant telemetry and can time out at scale; repeated failures appear in sanitized worker logs. Batch traversal increases detection latency when many targets exist. The Phase 6A probe checked only process liveness; Phase 6B adds the progress probe described above, while API health still does not expose worker status. No schema or network-boundary change was required. Isolated tests cover automatic creation, duplicate prevention, recovery, manual concurrency, rollback/retry, scheduling, shutdown and explicit investigation/report/review; opt-in disruptive E2E was not run.

## Phase 5E frontend refinement

The frontend adds a shared readability stylesheet, client-side pagination of the existing bounded investigation timeline (25 matching records per page), GET-only read retries and a review recovery guard. When a review outcome or conflict cannot be confirmed, another submission is blocked until the current report is successfully reloaded. The existing API, backend, network boundaries, provider budgets and explicit-write semantics are unchanged; no dependencies or migrations were added. Type check, 27 frontend tests and build passed. Browser visual and accessibility verification was unavailable.

## Phase 5D frontend experience

The incident page now maintains mounted Overview, Investigation and Report & review workspaces; compact subnavigation groups investigation assessment, hypotheses and evidence, and report summary, recommendations and supporting records. Switching views preserves component state, requests and selections. The existing API client, polling, explicit mutations, idempotency and conflict handling remain unchanged. Overview severity counts are computed from the bounded incident list; no synthetic trend data is introduced. Styling uses existing React/Vite dependencies. Type check, 22 tests, production build and live GET-only proxy checks passed; browser visual and keyboard verification was unavailable.

## Phase 5C report and review frontend

The report workspace reads incident-scoped report history and the latest investigation; it uses full report snapshots to select versions and their own review records. Explicit generation uses the backend's latest persisted investigation and idempotency semantics. Each recommendation has a bounded form, confirmation step, in-flight guard and abort cleanup. Decisions call the existing internal record-only endpoint; a 409 reloads that report's persisted state. The UI does not execute remediation, access a target or provider, or infer evidence mappings. Generic plans require operator assessment and reviewer identities are unverified. Type check, build and 18 frontend tests passed; live verification used GET only. No Phase 5C browser inspection or deployment occurred in this session.

## Phase 5B investigation workspace

The incident detail mounts a separate investigation component and extends the typed API client with latest and history GETs and explicit start/refresh POSTs. Requests use abort signals; a synchronous submission guard prevents duplicate actions. History returns full snapshots (up to 50); selection is local and uses no invented historical endpoint. Snapshot evidence IDs and timeline telemetry IDs are separately presented because their mapping is absent from the API. Provider output remains advisory; heuristic scores and diagnosis are backend-controlled. No target, provider, report or remediation access is added. Type check, build and 10 frontend tests passed; browser viewport inspection was unavailable.

## Phase 5A frontend

React and TypeScript use a centralized GET-only API client, hash-based navigation, reusable incident/status components, and a single non-overlapping 30-second monitoring poll with abort and timer cleanup. Individual incident details are fetched on navigation. Vite proxies `/api` to the backend for local or Compose development; the frontend does not access target networks, providers or the internal database directly. The incident list is bounded to 500, and target/service health and telemetry listing are not exposed by existing read APIs. The light responsive interface uses the existing React/Vite stack without new dependencies. Automated checks passed (4 frontend tests, type check, production build); proxy integration succeeded against the running backend. Browser viewport verification was unavailable.

## Phase 4C implementation — 2026-12-22

Report generation validates the latest persisted Phase 4B snapshot's incident, hypothesis, evidence, stance and telemetry ownership. An incident-scoped PostgreSQL advisory transaction lock serializes generation and decisions. The existing `reports` table stores a versioned structured snapshot in `blast_radius.phase4c`, together with standard diagnosis, evidence, confidence and timeline fields. Snapshot IDs bind reports to investigations; a repeated request for the same snapshot reuses the report. Existing `approval_decisions.package_version` stores the deterministic recommendation UUID, with `report_id` and `incident_id` enforcing the review scope. An identical decision is idempotent and a conflicting decision is rejected. Audit entries record internal report and decision writes.

The remediation engine is deterministic, uses validated investigation evidence and generates human-reviewed guidance only. It neither invokes an LLM nor executes remediation. Approval records a self-declared, unauthenticated reviewer and never triggers execution. Closed incidents receive retrospective guidance; inconclusive incidents receive evidence collection and escalation guidance. Report history is retained and later snapshots do not inherit approval.

Phase 4C routes are documented in README. Complete backend verification: **104 passed, 2 skipped, 1 warning in 48.33s**; skips are opt-in simulator tests. Eight running containers were healthy with platform-only backend and collector networking. The currently running containers were not rebuilt with Phase 4C in this task. No database migration was added. The user reported earlier Gemini/Groq adapter and Gemini end-to-end checks; those cloud checks were not repeated here.

## Phase 4B completion verification — 2026-12-22

The deterministic evaluator preserves its 0.70 selection threshold. Its capacity corroboration requires either a capacity-specific log and capacity metric or three consecutive saturated measurements plus a recent directed dependency, dependent-service acquisition error, failed trace and degraded health. Repeated observations do not add scoring weight. Contradictory healthy observations reduce the score. Confidence is an uncalibrated MVP heuristic and causal steps distinguish observation from inference. The nearest in-window dependency observation is selected, and cross-service corroboration requires it within five minutes of the log. Post-incident healthy observations are reported separately, without claiming they establish causation.

Gemini and Groq are optional fixed-endpoint adapters. Structured categories and evidence IDs are validated against deterministic candidates, raw telemetry messages are not sent, and provider prose is discarded in favor of locally rendered text. Provider output cannot alter scores or select a cause. A transaction-scoped incident lock, persisted attempt key and database-backed daily budget serialize and bound requests across processes and restarts. Budgets reset by UTC day, default to 10 requests and 40,000 conservative token reservation units, and reserve 4,096 plus the configured output cap per attempt. These units are not a provider billing guarantee. Missing configuration, exhaustion and provider errors retain deterministic fallback and record sanitized reasons. See README for environment variables.

Focused tests passed 37/37 and complete backend passed 96 with 2 opt-in skips. The opt-in simulator test passed on 2026-12-21 before the final nearest-observation refinement; the already-recovered incident was refreshed through the final deployed engine and returned a 0.70 capacity hypothesis using dependency observation `011fc055-71f9-4249-aa96-0ef6eee7dac8`. The development backend has no cloud provider configured, so live provider verification remains pending.

## Phase 4B observation history and Groq update

The collector inserts a timestamped `dependency_observation` audit record for each validated target-owned directed edge, at most once per edge per UTC minute using an advisory lock and stable hash identity. The existing `dependency_edges` row retains its first observation. Investigation selects at most 500 in-window observation records and 100 adjacent edge rows, matching target, endpoints and provenance, and reports the selected observation timestamp and audit ID. Missing observations do not imply continuous dependency existence. Refresh fingerprints include selected observation IDs and a rule version.

The optional fixed-endpoint Groq adapter receives deterministic categories, supporting evidence IDs and status only. It validates structured output categories and UUID references against the selected candidate evidence. Raw telemetry content is excluded. Output remains advisory, and deterministic evaluation alone sets diagnosis and scores. Free-form provider prose cannot be mechanically verified for factual grounding; callers must treat it as untrusted advisory text. Timeout, missing credentials, HTTP failure and malformed or unknown references fall back to deterministic evaluation. Groq is not configured in the verified deployment.

On 2026-12-21 the focused investigation/provider/collection suite passed 26 tests; full backend passed 85 with 2 opt-in skips. The live simulator retry passed in 61.04s with two competing 0.35 hypotheses and an inconclusive outcome. No inferred causal chain was emitted because the capacity-specific error evidence was absent. Eight services were healthy afterward and platform network isolation remained intact.

## Target A metric and dependency integration

The shared `connection_capacity` interpreter validates and distinguishes database-wide `pg_active_connections`/`max_connections` from application-pool `pg_connections_active`/`pool_max`. Original telemetry fields remain unchanged. The collector uses the bridge's fixed GET `/v1/dependencies`, backed only by Target A's fixed `/observability/dependencies`. It validates the response, registered service IDs, names, ownership and target before inserting an edge. The database uniqueness constraint and `ON CONFLICT DO NOTHING` retain the first actual collection timestamp without inventing a historical observation. Subsequent reads are audited. The existing schema stores only the first observation for each unique edge, so this version does not retain a time series of repeated observations; the bounded investigation window can exclude an older edge even if it is still observed later.

Generic connection-acquisition logs and error traces support an availability hypothesis but cannot alone establish capacity exhaustion. A specific capacity log and validated elevated capacity metric can corroborate across an observed directed dependency within the investigation window. Confidence thresholds are unchanged. Refresh fingerprints include a rule version so the new rules re-evaluate old snapshots once.

Verified 2026-12-21: 41 focused tests passed; full backend 80 passed, 2 opt-in live tests skipped, 1 existing warning. Backend, collector and bridge rebuilt; all eight services healthy and network isolation unchanged. The collector persisted one observed `shop-api` → `shop-db` configuration edge at `12:53:01 UTC` and a fresh `pg_active_connections` sample of 2/20 at `12:53:07 UTC`. Reinvestigation of the 12:27 incident remained inconclusive because the new edge postdates its window. No historical edge was fabricated.

## Phase 4B evidence and refresh update

Verification after the final source change: focused investigation tests **6 passed, 1 warning in 5.87s**; full backend **75 passed, 2 skipped, 1 warning in 47.39s**. Both skipped tests require the opt-in live simulator harness.

Each investigation selects up to 100 records per telemetry type nearest the incident onset within the bounded incident window. Cross-service correlation requires a persisted, time-windowed directed dependency edge and observations within five minutes. A selected capacity hypothesis can produce two structured steps, one observed capacity metric and one inferred connection-error association, both with source telemetry references. This remains an uncalibrated heuristic and temporal proximity plus dependency does not prove causation.

Explicit `POST /api/v1/incidents/{id}/investigation?refresh=true` runs under the existing per-incident lock. A fingerprint of selected event and edge IDs prevents duplicate snapshots when selected evidence is unchanged. Changed evidence creates a separate snapshot with separate hypothesis/evidence records and run-linked audit stages. `GET /api/v1/incidents/{id}/investigation/history` returns the latest 50 snapshots. Repeated refresh with genuinely changed telemetry can add history; no database schema changes were made. Existing audit snapshots remain available.

For the recovered development incident, the window contains API-service acquisition-error logs and traces, database-service `pg_active_connections` metrics and connection-error counters, but no persisted dependency edge. The evaluator accepts `pg_connections_active` with `pool_max`, while the observed metric is `pg_active_connections` with `max_connections`; its capacity log pattern also does not match the generic acquisition-error wording. Without the dependency and explicit capacity evidence, reinvestigation remains inconclusive. The development incident remains closed.

## Phase 4B investigation implementation

The investigation engine runs explicit understand, plan, retrieve, timeline, hypothesize, evaluate and diagnose stages. Transaction-scoped advisory locking and a completed audit snapshot make repeated starts idempotent. Existing Hypothesis and Evidence repositories persist candidates and source-linked supporting/contradicting observations; internal audit events record stage transitions and the result. Closed incidents remain closed. The workflow only reads the internal database and never invokes target operations or simulator controls.

Retrieval is limited to 500 telemetry records within 15 minutes either side of the incident, the affected services identified by incident evidence, and at most 100 adjacent dependency edges. Same-target, service-linked earlier incidents are returned as context. Timelines retain event IDs, timestamps and source labels. Observed dependencies are not asserted as causal chains. The deterministic capacity and availability evaluator applies the documented MVP scoring in README; it abstains below 0.70 or for tied leaders. The provider protocol is unimplemented and deterministic fallback always runs. A first snapshot is returned on later requests, so new telemetry is not automatically re-investigated.

Focused tests passed 3/3 after the final service-isolation adjustment. The complete backend suite passed 72 tests with 2 opt-in live tests skipped before that adjustment. Development incident `c69ce881-1f5f-458e-8c88-354b38ed7047` produced an inconclusive snapshot with availability confidence 0.35, three supporting evidence IDs, and missing independent causal evidence. No migration was added or applied.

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
