"""The bridge only makes fixed GETs and bounds upstream bodies."""
import importlib.util
from pathlib import Path

import httpx
from fastapi.testclient import TestClient


def _bridge():
    path = Path(__file__).resolve().parents[2] / "telemetry-bridge" / "app.py"
    spec = importlib.util.spec_from_file_location("bridge_test_app", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_bridge_streams_fixed_get_and_rejects_oversized_body(monkeypatch):
    bridge = _bridge()
    seen = []
    def respond(request):
        seen.append((request.method, request.url.path))
        return httpx.Response(200, content=b"x" * (bridge.MAX_RESPONSE_BYTES + 1))
    client = httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(bridge.httpx, "stream", lambda method, url, **kw: client.stream(method, url, **kw))
    try:
        with TestClient(bridge.app) as api:
            assert api.get("/v1/telemetry/metrics").status_code == 502
            assert api.get("/v1/dependencies").status_code == 502
            assert api.get("/v1/telemetry/unknown").status_code == 404
            assert api.post("/v1/telemetry/metrics").status_code == 405
        assert seen == [("GET", "/observability/telemetry"), ("GET", "/observability/dependencies")]
    finally:
        client.close()


def test_bridge_returns_valid_bounded_telemetry(monkeypatch):
    bridge = _bridge()
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"events": [{"id": 1}, {"id": 2}]})))
    monkeypatch.setattr(bridge.httpx, "stream", lambda method, url, **kw: client.stream(method, url, **kw))
    try:
        with TestClient(bridge.app) as api:
            assert api.get("/v1/telemetry/metrics?limit=1").json() == {"events": [{"id": 1}]}
    finally:
        client.close()
