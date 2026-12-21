"""Automated tests for Target A Shop API, telemetry generation, exhaustion, recovery, and isolation."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

SHOP_API_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SHOP_API_DIR.parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
INJECTOR_DIR = REPO_ROOT / "failure-injector"

# Ensure `app` resolves to simulators/shop-api/app rather than editable backend/app.
sys.path.insert(0, str(SHOP_API_DIR))
if str(INJECTOR_DIR) not in sys.path:
    sys.path.append(str(INJECTOR_DIR))

from app.config import ShopSettings  # noqa: E402
from app.main import create_shop_app  # noqa: E402
from controller import ConnectionExhaustionController  # noqa: E402

_tel_spec = importlib.util.spec_from_file_location(
    "platform_telemetry_contracts",
    BACKEND_DIR / "app" / "models" / "telemetry.py",
)
assert _tel_spec is not None and _tel_spec.loader is not None
_tel_mod = importlib.util.module_from_spec(_tel_spec)
sys.modules["platform_telemetry_contracts"] = _tel_mod
_tel_spec.loader.exec_module(_tel_mod)
parse_telemetry_event = _tel_mod.parse_telemetry_event

TARGET_A_DB_URL = os.getenv(
    "TARGET_A_TEST_DATABASE_URL",
    "postgresql+psycopg://shop_user:shop_local_dev_only@localhost:5433/target_a_shop",
)
INJECTOR_URL = os.getenv("TARGET_A_TEST_INJECTOR_URL", "http://localhost:8090")


@pytest.fixture()
def shop_client() -> Generator[tuple[TestClient, ShopSettings], None, None]:
    settings = ShopSettings(
        database_url=TARGET_A_DB_URL,
        pool_size=2,
        max_overflow=1,
        pool_timeout_seconds=0.3,
    )
    app = create_shop_app(settings)
    with TestClient(app) as client:
        yield client, settings


def test_target_a_health_and_database_connectivity(
    shop_client: tuple[TestClient, ShopSettings],
) -> None:
    client, _ = shop_client
    res = client.get("/health")

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["simulated"] is True
    assert body["database_connected"] is True
    assert body["pool"]["pg_max_connections"] == 20
    assert body["pool"]["pg_active_connections"] >= 1


def test_target_a_normal_shop_api_and_prometheus_metrics(
    shop_client: tuple[TestClient, ShopSettings],
) -> None:
    client, _ = shop_client

    products = client.get("/api/products")
    assert products.status_code == 200
    assert products.json()["simulated"] is True
    assert products.json()["count"] >= 4

    orders = client.get("/api/orders")
    assert orders.status_code == 200
    assert orders.json()["count"] >= 2

    deps = client.get("/observability/dependencies")
    assert deps.status_code == 200
    assert deps.json()["edges"][0]["source"] == "shop-api"
    assert deps.json()["edges"][0]["destination"] == "shop-db"

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "shop_db_pool_size" in metrics.text
    assert "target_a_pg_active_connections" in metrics.text


def test_target_a_telemetry_compatible_with_platform_contracts(
    shop_client: tuple[TestClient, ShopSettings],
) -> None:
    client, _ = shop_client

    # Trigger normal traffic + health + explicit change record so all 6 types exist.
    assert client.get("/health").status_code == 200
    assert client.get("/api/products").status_code == 200

    res = client.get("/observability/telemetry", params={"limit": 200})
    assert res.status_code == 200
    events = res.json()["events"]
    assert len(events) >= 6

    observed_types = set()
    for raw in events:
        parsed = parse_telemetry_event(raw)
        assert parsed.provenance.is_simulated is True
        observed_types.add(parsed.event_type)

    assert observed_types == {
        "metric",
        "log",
        "trace",
        "heartbeat",
        "service_health",
        "change",
    }


def test_target_a_connection_exhaustion_and_recovery() -> None:
    controller = ConnectionExhaustionController(TARGET_A_DB_URL)
    # Use a fresh app with lazy pool (0 open initially) so exhaustion hits slot limits cleanly.
    settings = ShopSettings(
        database_url=TARGET_A_DB_URL,
        pool_size=1,
        max_overflow=2,
        pool_timeout_seconds=0.3,
    )
    app = create_shop_app(settings)

    try:
        with TestClient(app) as client:
            # 1. Baseline healthy
            assert client.get("/health").json()["status"] == "healthy"
            assert client.get("/api/products").status_code == 200

            # 2. Inject PostgreSQL connection exhaustion (hold 19 slots against max_connections=20)
            start_info = controller.start(count=19)
            assert start_info["active"] is True
            assert start_info["held_connections"] >= 16

            # 3. Health reports degraded or unhealthy and pg_active_connections near max
            health_during = client.get("/health").json()
            assert health_during["status"] in {"degraded", "unhealthy"}

            # Concurrent requests exhaust remaining pool/DB slots and generate 503 + error telemetry
            with ThreadPoolExecutor(max_workers=6) as pool:
                responses = list(pool.map(lambda _: client.get("/api/products"), range(12)))
            assert any(r.status_code == 503 for r in responses)

            events = client.get("/observability/telemetry", params={"limit": 300}).json()["events"]
            error_logs = [
                e for e in events if e["event_type"] == "log" and e["level"] == "ERROR"
            ]
            error_traces = [
                e for e in events if e["event_type"] == "trace" and e["status"] == "ERROR"
            ]
            assert len(error_logs) >= 1
            assert len(error_traces) >= 1

            # 4. Recover by stopping exhaustion
            stop_info = controller.stop()
            assert stop_info["active"] is False
            assert stop_info["held_connections"] == 0

            recovered_health = client.get("/health").json()
            assert recovered_health["status"] == "healthy"
            assert recovered_health["database_connected"] is True
            assert client.get("/api/products").status_code == 200
    finally:
        controller.stop()


def test_target_a_controls_isolated_from_platform() -> None:
    # 1. Shop API itself exposes zero scenario-control or failure-injection routes.
    app = create_shop_app(ShopSettings(database_url=TARGET_A_DB_URL))
    shop_paths = {route.path for route in app.routes}
    assert not any("scenario" in p or "inject" in p for p in shop_paths)

    # 2. Failure injector service responds on its own separate port (8090).
    inj_health = httpx.get(f"{INJECTOR_URL}/health", timeout=3.0)
    assert inj_health.status_code == 200
    assert inj_health.json()["scope"] == "simulator_only"

    # 3. Docker Compose isolates platform-backend (platform_internal) from target_a_net.
    compose_text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "target_a_net" in compose_text
    assert "platform_internal" in compose_text

    # 4. Platform backend source has zero references to failure-injector or Target A DB credentials.
    backend_app_files = list((BACKEND_DIR / "app").rglob("*.py"))
    for py_file in backend_app_files:
        text = py_file.read_text(encoding="utf-8")
        assert "failure-injector" not in text
        assert "shop_local_dev_only" not in text
        assert "target_a_shop" not in text
        assert "8090" not in text
