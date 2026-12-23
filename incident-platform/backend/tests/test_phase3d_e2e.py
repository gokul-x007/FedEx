"""Opt-in live Phase 3D test; runs against the existing compose stack only."""
from __future__ import annotations
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import create_engine, text

pytestmark = pytest.mark.skipif(os.getenv("PHASE3D_E2E") != "1", reason="requires running compose stack")
TARGET = "11111111-1111-4111-8111-111111111111"

def test_normal_incident_recovery_collection_persists_distinguishable_evidence() -> None:
    """The operator invokes injector; the platform only polls the bridge/ingests."""
    shop, injector = os.getenv("SHOP_URL", "http://host.docker.internal:8001"), os.getenv("INJECTOR_URL", "http://host.docker.internal:8090")
    engine = create_engine(os.environ["PHASE3D_DATABASE_URL"])
    started = datetime.now(UTC)
    controller = httpx.Client(timeout=8.0)
    try:
        assert controller.get(f"{shop}/health").json()["status"] == "healthy"
        assert controller.get(f"{shop}/api/products").status_code == 200
        time.sleep(12)  # one bounded collector interval
        start = controller.post(f"{injector}/scenarios/db-exhaustion/start", json={"hold_connections": 19})
        assert start.status_code == 200 and start.json()["active"] is True
        assert start.json()["held_connections"] >= 16
        assert controller.get(f"{shop}/health").json()["status"] in {"degraded", "unhealthy"}
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(lambda _: httpx.get(f"{shop}/api/products", timeout=5.0), range(16)))
        assert any(response.status_code == 503 for response in responses)
        time.sleep(12)
        assert controller.post(f"{injector}/scenarios/db-exhaustion/stop").status_code == 200
        assert controller.get(f"{shop}/health").json()["status"] == "healthy"
        time.sleep(12)
        with engine.connect() as conn:
            all_rows = conn.execute(text("SELECT event_type, name, payload FROM telemetry_events WHERE target_id=:target"), {"target":TARGET}).all()
            rows = conn.execute(text("SELECT event_type, name, payload FROM telemetry_events WHERE target_id=:target AND occurred_at>=:started"), {"target":TARGET,"started":started}).all()
        kinds = {row.event_type for row in all_rows}
        assert {"metric","log","trace","heartbeat","service_health","change"} <= kinds
        assert any(row.event_type == "log" and "error" in row.name for row in rows)
        assert any(row.event_type == "change" and "degraded" in str(row.payload) for row in rows)
    finally:
        controller.post(f"{injector}/scenarios/db-exhaustion/stop")
        controller.close(); engine.dispose()


def test_phase4a_live_detection_and_recovery() -> None:
    """Exercise the local simulator through the operator-only harness."""
    shop = os.getenv("SHOP_URL", "http://localhost:8001")
    injector = os.getenv("INJECTOR_URL", "http://localhost:8090")
    backend = os.getenv("BACKEND_URL", "http://localhost:8000")
    engine = create_engine(os.environ["PHASE3D_DATABASE_URL"])
    started = datetime.now(UTC)
    client = httpx.Client(timeout=10)
    ids = []
    try:
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT current_database()")) == "platform_internal"
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0002_integrity_hardening"
        assert client.get(f"{shop}/health").json()["status"] == "healthy"
        time.sleep(12)
        fresh_dependencies = 0
        for _ in range(70):
            with engine.connect() as conn:
                fresh_dependencies = conn.scalar(text("SELECT count(*) FROM audit_events WHERE target_id=:target AND operation='dependency_observation' AND occurred_at>=:started"), {"target": TARGET, "started": started})
            if fresh_dependencies:
                break
            time.sleep(1)
        assert fresh_dependencies > 0
        baseline = client.post(f"{backend}/api/v1/incidents/detect", json={"target_id": TARGET})
        baseline.raise_for_status()
        assert baseline.json()["created_incident_ids"] == []
        before = client.get(f"{backend}/api/v1/incidents", params={"target_id": TARGET, "limit": 500})
        before.raise_for_status()
        existing_ids = {item["id"] for item in before.json()}
        response = client.post(f"{injector}/scenarios/db-exhaustion/start", json={"hold_connections": 19})
        response.raise_for_status()
        assert response.json()["active"] is True
        assert response.json()["held_connections"] >= 16
        abnormal = client.get(f"{shop}/health").json()["status"]
        assert abnormal in {"degraded", "unhealthy"}
        with ThreadPoolExecutor(max_workers=24) as pool:
            responses = list(pool.map(lambda _: httpx.get(f"{shop}/api/products", timeout=10), range(48)))
        assert any(response.status_code == 503 for response in responses)
        time.sleep(15)
        with engine.connect() as conn:
            abnormal_count = conn.scalar(text("SELECT count(*) FROM telemetry_events WHERE target_id=:target AND event_type='service_health' AND occurred_at>=:started AND payload->>'health_status' IN ('unhealthy','degraded')"), {"target": TARGET, "started": started})
        assert abnormal_count > 0
        # The worker may create the incident before a manual request runs.
        # Poll the read API for genuinely new incidents rather than assuming
        # that the manual endpoint owns the creation race.
        by_id = {}
        for _ in range(90):
            listed = client.get(f"{backend}/api/v1/incidents", params={"target_id": TARGET, "limit": 500})
            listed.raise_for_status()
            by_id = {item["id"]: item for item in listed.json()}
            ids = list(set(by_id) - existing_ids)
            if ids:
                break
            time.sleep(1)
        assert ids, "Automatic detection did not create an incident within the bounded wait."
        for incident_id in ids:
            detail = client.get(f"{backend}/api/v1/incidents/{incident_id}")
            detail.raise_for_status()
            assert detail.json() == by_id[incident_id]
            assert detail.json()["severity"] in {"high", "critical"}
        with engine.connect() as conn:
            evidence_before = conn.execute(text("SELECT e.incident_id, count(*), count(t.id) FROM evidence e LEFT JOIN telemetry_events t ON t.id=e.telemetry_event_id WHERE e.incident_id = ANY(CAST(:ids AS uuid[])) GROUP BY e.incident_id"), {"ids": ids}).all()
        assert len(evidence_before) == len(ids) and all(row[1] > 0 and row[1] == row[2] for row in evidence_before)
        investigation_id = next(i for i in ids if by_id[i]["category"] == "service_health")
        investigation_response = client.post(f"{backend}/api/v1/incidents/{investigation_id}/investigation")
        investigation_response.raise_for_status()
        investigation = investigation_response.json()
        assert client.get(f"{backend}/api/v1/incidents/{investigation_id}/investigation").json() == investigation
        assert investigation["dependencies"] and investigation["hypotheses"]
        assert all(0 <= h["confidence"] <= 1 for h in investigation["hypotheses"])
        assert investigation["status"] == "inconclusive" or investigation["causal_chain"]
        evidence_ids = [ref for hypothesis in investigation["hypotheses"] for ref in hypothesis["supporting_evidence_ids"] + hypothesis["contradictory_evidence_ids"]]
        with engine.connect() as conn:
            valid_count = conn.scalar(text("SELECT count(*) FROM evidence e JOIN telemetry_events t ON t.id=e.telemetry_event_id WHERE e.incident_id=:incident AND e.id=ANY(CAST(:ids AS uuid[])) AND t.target_id=e.target_id"), {"incident": investigation_id, "ids": evidence_ids})
        assert valid_count == len(evidence_ids) and valid_count > 0
        print("PHASE4B investigation", {key: investigation.get(key) for key in ("status", "root_cause", "confidence", "provider_status", "hypotheses", "causal_chain")}, flush=True)
        repeat = client.post(f"{backend}/api/v1/incidents/detect", json={"target_id": TARGET})
        repeat.raise_for_status()
        assert repeat.json()["created_incident_ids"] == []
        print("PHASE4A abnormal", abnormal, "incidents", [by_id[i] for i in ids], "evidence", [(str(r[0]), r[1]) for r in evidence_before], flush=True)
        recovered_at = datetime.now(UTC)
        client.post(f"{injector}/scenarios/db-exhaustion/stop").raise_for_status()
        assert client.get(f"{shop}/health").json()["status"] == "healthy"
        time.sleep(15)
        with engine.connect() as conn:
            healthy_count = conn.scalar(text("SELECT count(*) FROM telemetry_events WHERE target_id=:target AND event_type='service_health' AND occurred_at>=:recovered AND payload->>'health_status'='healthy'"), {"target": TARGET, "recovered": recovered_at})
        assert healthy_count > 0
        client.post(f"{backend}/api/v1/incidents/detect", json={"target_id": TARGET}).raise_for_status()
        after = {incident_id: client.get(f"{backend}/api/v1/incidents/{incident_id}").json() for incident_id in ids}
        health_ids = [incident_id for incident_id in ids if by_id[incident_id]["category"] == "service_health"]
        assert health_ids and all(after[incident_id]["status"] == "closed" for incident_id in health_ids)
        with engine.connect() as conn:
            evidence_after = conn.execute(text("SELECT e.incident_id, count(*) FROM evidence e WHERE e.incident_id = ANY(CAST(:ids AS uuid[])) GROUP BY e.incident_id"), {"ids": ids}).all()
        assert all(dict((str(r[0]), r[1]) for r in evidence_after)[str(row[0])] >= row[1] for row in evidence_before)
        print("PHASE4A recovered", after, "fresh_health", healthy_count, "evidence", [(str(r[0]), r[1]) for r in evidence_after], flush=True)
    finally:
        try:
            client.post(f"{injector}/scenarios/db-exhaustion/stop").raise_for_status()
        finally:
            client.close()
            engine.dispose()
