from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest

from app.adapters.target_a import AdapterError, ReadOnlyTargetAAdapters
from app.collection import TelemetryCollector
from app.models.metric_normalization import connection_capacity

def event() -> dict[str, object]:
    return {"event_id": str(uuid4()), "target_id": str(uuid4()), "event_type": "metric", "name": "test_metric", "occurred_at": datetime.now(UTC).isoformat(), "observed_at": datetime.now(UTC).isoformat(), "source": "test", "provenance": {"is_simulated": True}, "payload": {}, "value": 1.0, "unit": "count"}

def client(handler): return httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")

def test_all_six_adapters_use_fixed_get_paths_and_validate_events() -> None:
    seen: list[tuple[str, str]] = []
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        return httpx.Response(200, json={"events": [event()]})
    adapters = ReadOnlyTargetAAdapters()
    with client(handler) as http:
        for name in ("read_metrics", "read_logs", "read_traces", "read_change_events", "read_heartbeats", "read_service_health"):
            assert len(adapters.read(name, http)) == 1
    assert all(method == "GET" for method, _ in seen)
    assert {path for _, path in seen} == {"/v1/telemetry/metrics", "/v1/telemetry/logs", "/v1/telemetry/traces", "/v1/telemetry/change-events", "/v1/telemetry/heartbeats", "/v1/telemetry/service-health"}

@pytest.mark.parametrize("status,body", [(503, {}), (200, {"events": [{"event_id": "invalid"}]})])
def test_adapter_rejects_unavailable_and_malformed_responses(status, body) -> None:
    with client(lambda _: httpx.Response(status, json=body)) as http:
        with pytest.raises(AdapterError): ReadOnlyTargetAAdapters().read_metrics(http)

def test_adapter_rejects_oversized_response() -> None:
    with client(lambda _: httpx.Response(200, content=b"x" * 512_001)) as http:
        with pytest.raises(AdapterError): ReadOnlyTargetAAdapters().read_metrics(http)

def test_adapter_rejects_timeout_and_unsupported_capability() -> None:
    with client(lambda _: (_ for _ in ()).throw(httpx.ReadTimeout("timed out"))) as http:
        with pytest.raises(AdapterError): ReadOnlyTargetAAdapters().read_metrics(http)
    with pytest.raises(AdapterError):
        ReadOnlyTargetAAdapters().read("read_arbitrary_url", http)  # type: ignore[arg-type]

@pytest.mark.parametrize("url", ["https://telemetry-bridge:8010", "http://evil:8010", "http://telemetry-bridge:9999", "http://telemetry-bridge:8010/path", "http://user@telemetry-bridge:8010"])
def test_adapter_rejects_unapproved_destinations(url: str) -> None:
    with pytest.raises(AdapterError): ReadOnlyTargetAAdapters(url)

def test_collector_is_bounded_and_duplicate_safe() -> None:
    raw = event()
    calls: list[str] = []
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.method == "GET": return httpx.Response(200, json={"events": [raw]})
        return httpx.Response(201, json={"accepted_count": 0, "deduplicated_count": 1})
    adapters = ReadOnlyTargetAAdapters(max_events=1)
    # Share the mock transport by providing an adapter wrapper; production code still owns its client.
    original = httpx.Client
    def mock_client(*_args, **_kwargs):
        return original(transport=httpx.MockTransport(handler), base_url="http://test")
    class MockAdapters:
        def read(self, capability, _client): return adapters.read(capability, mock_client())
        def read_dependencies(self, _client):
            from app.adapters.target_a import DependencyResponse
            return DependencyResponse(target_id=uuid4(), simulated=True, provenance="simulator_configuration", services=[], edges=[])
    audits = []
    collector = TelemetryCollector(MockAdapters(), batch_size=1, audit_writer=lambda *args: audits.append(args), dependency_writer=lambda _: None)
    # Patch httpx.Client construction only inside this test's collector call.
    httpx.Client = mock_client  # type: ignore[assignment]
    try: outcome = collector.poll_once()
    finally: httpx.Client = original  # type: ignore[assignment]
    assert outcome.received == 6 and outcome.deduplicated == 6 and outcome.failures == 0
    assert calls.count("/api/v1/telemetry/events") == 6
    assert collector.last_status == "healthy" and len(audits) == 14


def test_actual_connection_metrics_are_normalized_without_mixing_scopes():
    database = connection_capacity("pg_active_connections", 19, "connections", {"max_connections": 20})
    pool = connection_capacity("pg_connections_active", 9, "connections", {"pool_max": 10})
    assert (database.scope, database.value, database.limit) == ("database", 19, 20)
    assert (pool.scope, pool.value, pool.limit) == ("application_pool", 9, 10)
    assert connection_capacity("pg_active_connections", 19, "connections", {"pool_max": 20}) is None
    assert connection_capacity("pg_active_connections", 19, "connections", {"max_connections": True}) is None


def test_dependency_adapter_contract_and_fixed_get():
    source, dest, target = uuid4(), uuid4(), uuid4()
    body = {"simulated": True, "target_id": str(target), "provenance": "simulator_configuration",
            "services": [{"service_id": str(source), "name": "api", "type": "api"}, {"service_id": str(dest), "name": "db", "type": "database"}],
            "edges": [{"source_service_id": str(source), "source": "api", "destination_service_id": str(dest), "destination": "db", "provenance": "simulator_configuration"}]}
    with client(lambda req: httpx.Response(200, json=body) if req.method == "GET" and req.url.path == "/v1/dependencies" else httpx.Response(404)) as http:
        assert ReadOnlyTargetAAdapters().read_dependencies(http).edges[0].destination_service_id == dest
    body["edges"][0]["destination_service_id"] = str(source)
    with client(lambda _: httpx.Response(200, json=body)) as http:
        with pytest.raises(AdapterError): ReadOnlyTargetAAdapters().read_dependencies(http)
