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
        start = controller.post(f"{injector}/scenarios/db-exhaustion/start", json={"connections": 19})
        assert start.status_code == 200 and start.json()["active"] is True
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
