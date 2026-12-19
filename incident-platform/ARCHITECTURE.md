# Architecture

## Overview

**the platform** is a read-only, system-agnostic, evidence-driven incident root cause analysis platform. It works deterministically without an LLM; optional LLM providers (Ollama or Azure OpenAI) are restricted strictly to natural-language explanation of completed deterministic results.

## Approved 10-Layer Architecture

| Layer | Responsibility | Phase | Current State (Phase 1) |
| :--- | :--- | :--- | :--- |
| 1. Target systems | Disposable simulators: Target A (shop API + PostgreSQL, first priority) and Target B (website + API, secondary). Separate failure injector outside platform control. | Phase 3 | Placeholder dirs only |
| 2. Read-only adapters & safety guard | Named read-only operations (`read_metrics`, `read_logs`, `read_traces`, `read_change_events`, `read_heartbeats`, `read_service_health`), strict allowlist, timeouts, bounded sizes, fail-closed audit logging. No write/exec/SQL/shell methods. | Phase 2–3 | Empty `app/adapters/`, `app/audit/` |
| 3. Universal telemetry model | Pydantic events (`metric`, `log`, `trace`, `change`, `heartbeat`) with provenance, timezone-aware timestamps, and transparent rejection of invalid payloads. | Phase 2 | Empty `app/models/` |
| 4. Anomaly detection | Rolling median/MAD per `(target, service, metric)` baseline, min sample count, separate missing-signal detection, what-changed detection. | Phase 4 | Empty `app/detection/` |
| 5. Dependency discovery | NetworkX directed graph built primarily from OpenTelemetry trace spans with explicit simulator-config fallback and edge provenance. | Phase 4 | Empty `app/graph/` |
| 6. Investigation workflow | LangGraph deterministic workflow: Investigator → Correlator → Candidate Generator → What-If Verifier → Challenger. | Phase 5 | Empty `app/investigation/` |
| 7. What-if verification & confidence engine | Fixed weighted formula (`0.30*metric_correlation + 0.25*temporal_order + 0.25*dependency_relation + 0.20*log_trace_evidence`), documented 0–1 rubrics, calibration metadata, abstention (`inconclusive`). | Phase 5 | Empty `app/confidence/` |
| 8. Diagnosis report | Persisted structured report with supporting/contradicting evidence IDs, alternatives ruled out, timeline, blast radius, formula/calibration versions, simulated-vs-live label, optional LLM explanation metadata. | Phase 2, 5 | Not implemented |
| 9. Optional Level 2 advisory package | Remediation recommendations, risk/impact, validation, rollback, human approval decision recording only (never executes changes). | Phase 7 (post-approval) | Not implemented |
| 10. React dashboard | Incident list, timeline replay, Cytoscape.js graph, report/evidence views, score breakdown, read-only audit proof panel. | Phase 6 (shell in Phase 1) | Minimal live `/api/v1/health` shell |

## Phase 1 Runtime Topology

```mermaid
flowchart LR
    User["Developer Browser / curl"] -->|"http://localhost:5173"| FE["platform-frontend\n(Vite 6 + React 19 + Tailwind 4)"]
    User -->|"http://localhost:8000"| BE["platform-backend\n(FastAPI + Uvicorn, Python 3.13)"]
    FE -->|"/api proxy -> http://backend:8000"| BE
    PG["platform-postgres\n(postgres:16-alpine, :5432)\nPlatform Internal DB ONLY"]
    BE -.->|"No DB connection yet\n(Scheduled for Phase 2)"| PG
```

## Non-Negotiable Safety Boundaries

1. **Read-only target boundary:** The platform must never contain routes, credentials, APIs, adapter methods, or network paths capable of mutating an investigated target or triggering the failure injector.
2. **Internal DB vs. target DB separation:** `platform-postgres` (`incident-platform_postgres_internal_data` volume) stores **only** the platform's internal records (incidents, evidence, reports, audit events). Writes to `platform-postgres` are internal operations and must never be conflated with target writes.
3. **Audit truthfulness:** Audit records (Phase 2+) must separately track target read attempts, successful target reads, failed target reads, blocked target-write attempts, and successful target writes (a critical failure). No fabricated audit records.
4. **Ground-truth isolation:** Evaluation labels must stay outside the live analysis database / inaccessible to the diagnosis pipeline.
5. **LLM isolation:** `LLM_PROVIDER=none` is the default. Optional Ollama or Azure OpenAI integrations cannot select diagnoses, alter evidence IDs, assign confidence scores, override `inconclusive`, or call tools.
6. **Secret hygiene:** `Settings` uses `SecretStr` for credentials (`database_url`, `azure_openai_api_key`). Startup logs emit only `public_summary()`.
7. **Simulated telemetry labelling:** Any simulator-generated telemetry added in Phase 3+ must preserve source identity and be clearly marked as simulated.

## Phase 1 API Surface

- `GET /api/v1/health` — Returns `status`, `platform`, `phase`, `request_id` (also in `X-Request-ID` header), `llm_provider`, and `database_status` (`"not_configured_in_phase_1"`).

No incident, ingestion, collection, analysis, command, or mutation routes exist in Phase 1.
