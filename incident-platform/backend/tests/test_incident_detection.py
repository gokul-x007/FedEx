"""Phase 4A integration tests against isolated PostgreSQL revision 0002."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Generator
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db import IncidentRepository, ServiceRepository, TargetRepository, TelemetryEventRepository, get_db_session
from app.detection.engine import Finding, _active_incident, _category_code, _key, _key_prefix
from app.api.incidents import _category
from app.db.models import Incident
from app.main import create_app
from app.models.telemetry import parse_telemetry_event

BACKEND_DIR = Path(__file__).resolve().parents[1]
ADMIN_DB_URL = os.getenv("TEST_ADMIN_DATABASE_URL", "postgresql+psycopg://platform_dev:change_me_local_dev_only@localhost:5432/postgres")
TEST_DB_NAME = "platform_test_phase4a_0002"
TEST_DB_URL = os.getenv("TEST_DETECTION_DATABASE_URL", f"postgresql+psycopg://platform_dev:change_me_local_dev_only@localhost:5432/{TEST_DB_NAME}")


@pytest.fixture(scope="module")
def engine() -> Generator[Engine, None, None]:
    db_engine = create_engine(TEST_DB_URL, future=True)
    with db_engine.connect() as conn:
        current_db = conn.scalar(text("SELECT current_database()"))
    if current_db != TEST_DB_NAME or current_db == "platform_internal":
        db_engine.dispose()
        raise RuntimeError("Phase 4A tests require the dedicated platform_test_phase4a_0002 database.")
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["database_url"] = TEST_DB_URL
    command.upgrade(config, "0002_integrity_hardening")
    with db_engine.connect() as conn:
        revision = conn.scalar(text("SELECT version_num FROM alembic_version"))
    if revision != "0002_integrity_hardening":
        db_engine.dispose()
        raise RuntimeError("Phase 4A isolated test database is not at revision 0002_integrity_hardening.")
    yield db_engine
    db_engine.dispose()


@pytest.fixture()
def client(engine: Engine) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    app = create_app(Settings(_env_file=None, database_url=None))
    def override() -> Generator[Session, None, None]:
        session = factory()
        try:
            yield session
        finally:
            session.close()
    app.dependency_overrides[get_db_session] = override
    with TestClient(app) as test_client:
        yield test_client, factory
    app.dependency_overrides.clear()


def _seed(factory: sessionmaker[Session]) -> tuple[UUID, UUID]:
    with factory() as session:
        target = TargetRepository(session).create(slug=f"detection-{uuid4().hex[:8]}", name="Detection target")
        service = ServiceRepository(session).create(target_id=target.id, name="shop-api")
        session.commit()
        return target.id, service.id


def _event(target: UUID, service: UUID, kind: str, occurred: datetime, **values: object) -> None:
    data: dict[str, object] = {
        "event_id": str(uuid4()), "target_id": str(target), "service_id": str(service),
        "event_type": kind, "name": values.pop("name", kind), "occurred_at": occurred.isoformat(),
        "source": "test", "provenance": {"is_simulated": True},
    }
    data.update(values)
    return parse_telemetry_event(data)  # type: ignore[return-value]


def _store(factory: sessionmaker[Session], *events: object) -> None:
    with factory() as session:
        repo = TelemetryEventRepository(session)
        for event in events:
            repo.create_from_contract(event)  # type: ignore[arg-type]
        session.commit()


def test_service_health_contract_status_is_retained_after_persistence(client: tuple[TestClient, sessionmaker[Session]]) -> None:
    _, factory = client
    target, service = _seed(factory)
    event = _event(target, service, "service_health", datetime(2026, 12, 21, tzinfo=UTC),
                   health_status="degraded", latency_ms=250.0, details="pool pressure",
                   payload={"collector_note": "kept"})
    _store(factory, event)
    with factory() as session:
        stored = TelemetryEventRepository(session).get_by_event_id(event.event_id)
        assert stored is not None
        assert stored.payload == {"collector_note": "kept", "health_status": "degraded", "latency_ms": 250.0, "details": "pool pressure"}


def test_supported_detection_correlation_ids_fit_database_limit() -> None:
    target, service, occurrence = uuid4(), uuid4(), uuid4()
    for category in ("service_health", "sustained_metric_threshold", "repeated_error_log"):
        assert len(_key(target, service, category, occurrence)) <= 128
    metric_key = _key(target, service, "sustained_metric_threshold", occurrence, "pg_connections_active")
    assert len(metric_key) <= 128
    assert _category_code("sustained_metric_threshold") == "smt"
    assert _category(Incident(correlation_id=metric_key)) == "sustained_metric_threshold"
    legacy = f"p4a:{target.hex}:{service.hex}:sustained_metric_threshold:{occurrence.hex}"
    assert _category(Incident(correlation_id=legacy)) == "sustained_metric_threshold"


def test_normal_and_insufficient_telemetry_create_no_incident(client: tuple[TestClient, sessionmaker[Session]]) -> None:
    api, factory = client
    target, service = _seed(factory)
    now = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, _event(target, service, "service_health", now, health_status="healthy"), _event(target, service, "metric", now, name="pg_connections_active", value=40, unit="connections", payload={"pool_max": 100}))
    response = api.post("/api/v1/incidents/detect", json={"target_id": str(target)})
    assert response.status_code == 200
    assert response.json()["created_incident_ids"] == []


def test_transition_error_evidence_severity_dedup_and_recovery(client: tuple[TestClient, sessionmaker[Session]]) -> None:
    api, factory = client
    target, service = _seed(factory)
    now = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory,
        _event(target, service, "service_health", now, health_status="healthy"),
        _event(target, service, "service_health", now + timedelta(minutes=1), health_status="unhealthy"),
        _event(target, service, "log", now + timedelta(minutes=1), message="remaining connection slots are reserved", level="ERROR"),
        _event(target, service, "log", now + timedelta(minutes=2), message="remaining connection slots are reserved", level="ERROR"),
    )
    first = api.post("/api/v1/incidents/detect", json={"target_id": str(target)})
    assert first.status_code == 200
    assert len(first.json()["created_incident_ids"]) == 1
    assert first.json()["evidence_added"] == 4
    incidents = api.get("/api/v1/incidents", params={"target_id": str(target), "severity": "critical"})
    assert incidents.status_code == 200
    health = incidents.json()[0]
    assert health["category"] == "service_health"
    assert health["affected_service_id"] == str(service)
    detail = api.get(f"/api/v1/incidents/{health['id']}")
    assert detail.status_code == 200
    assert "transitioned" in detail.json()["reason"]
    second = api.post("/api/v1/incidents/detect", json={"target_id": str(target)})
    assert second.status_code == 200
    assert second.json()["created_incident_ids"] == []
    _store(factory, _event(target, service, "service_health", now + timedelta(minutes=3), health_status="healthy"))
    recovered = api.post("/api/v1/incidents/detect", json={"target_id": str(target)})
    assert recovered.status_code == 200
    assert api.get(f"/api/v1/incidents/{health['id']}").json()["status"] == "closed"


def test_sustained_metric_and_invalid_requests(client: tuple[TestClient, sessionmaker[Session]]) -> None:
    api, factory = client
    target, service = _seed(factory)
    now = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, *[
        _event(target, service, "metric", now + timedelta(minutes=index), name="pg_connections_active", value=95, unit="connections", payload={"pool_max": 100})
        for index in range(3)
    ])
    response = api.post("/api/v1/incidents/detect", json={"target_id": str(target)})
    assert response.status_code == 200
    listed = api.get("/api/v1/incidents", params={"target_id": str(target), "severity": "critical"})
    assert listed.status_code == 200
    assert listed.json()[0]["category"] == "sustained_metric_threshold"
    assert api.post("/api/v1/incidents/detect", json={}).status_code == 422
    assert api.post("/api/v1/incidents/detect", json={"target_id": str(uuid4())}).status_code == 404
    assert api.get("/api/v1/incidents", params={"severity": "unsafe"}).status_code == 422


def test_target_a_database_capacity_contract_creates_critical_incident(client):
    api, factory = client
    target, service = _seed(factory)
    now = datetime(2026, 12, 21, tzinfo=UTC)
    events = [_event(target, service, "metric", now + timedelta(minutes=i), name="pg_active_connections",
                     value=19, unit="connections", payload={"max_connections": 20}) for i in range(3)]
    _store(factory, *events)
    result = api.post("/api/v1/incidents/detect", json={"target_id": str(target)})
    assert result.status_code == 200 and len(result.json()["created_incident_ids"]) == 1
    incident = api.get(f"/api/v1/incidents/{result.json()['created_incident_ids'][0]}").json()
    assert incident["category"] == "sustained_metric_threshold" and incident["severity"] == "critical"
    with factory() as session:
        stored = TelemetryEventRepository(session).get_by_event_id(events[0].event_id)
        assert stored.name == "pg_active_connections" and stored.numeric_value == 19
        assert stored.unit == "connections" and stored.payload == {"max_connections": 20}


def _detect(api: TestClient, target: UUID) -> dict:
    response = api.post("/api/v1/incidents/detect", json={"target_id": str(target)})
    assert response.status_code == 200
    return response.json()


def _err(target: UUID, service: UUID, at: datetime, message: str = "remaining connection slots are reserved"):
    return _event(target, service, "log", at, message=message, level="ERROR")


def test_additional_matching_telemetry_does_not_duplicate_ongoing_incident(client) -> None:
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, _err(target, service, t), _err(target, service, t + timedelta(minutes=1)))
    first = _detect(api, target)
    assert len(first["created_incident_ids"]) == 1
    _store(factory, _err(target, service, t + timedelta(minutes=2)))
    second = _detect(api, target)
    assert second["created_incident_ids"] == []
    assert api.get("/api/v1/incidents", params={"target_id": str(target)}).json().__len__() == 1


def test_recovery_then_genuine_recurrence_creates_new_incident(client) -> None:
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, _event(target, service, "service_health", t, health_status="healthy"),
           _event(target, service, "service_health", t + timedelta(minutes=1), health_status="unhealthy"))
    first = _detect(api, target)["created_incident_ids"][0]
    _store(factory, _event(target, service, "service_health", t + timedelta(minutes=2), health_status="healthy"))
    _detect(api, target)
    _store(factory, _event(target, service, "service_health", t + timedelta(minutes=3), health_status="unhealthy"))
    result = _detect(api, target)
    assert len(result["created_incident_ids"]) == 1
    assert result["created_incident_ids"][0] != first


def test_closed_historical_incident_and_evidence_are_preserved(client) -> None:
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, _event(target, service, "service_health", t, health_status="healthy"),
           _event(target, service, "service_health", t + timedelta(minutes=1), health_status="unhealthy"))
    incident_id = _detect(api, target)["created_incident_ids"][0]
    with factory() as session:
        before = IncidentRepository(session).get_by_id(UUID(incident_id))
        old_window = before.window_start
        evidence_count = len(before.evidence_items)
    _store(factory, _event(target, service, "service_health", t + timedelta(minutes=2), health_status="healthy"))
    _detect(api, target)
    with factory() as session:
        closed = IncidentRepository(session).get_by_id(UUID(incident_id))
        old_end = closed.window_end
        old_evidence = len(closed.evidence_items)
    _store(factory, _event(target, service, "service_health", t + timedelta(minutes=3), health_status="unhealthy"))
    _detect(api, target)
    with factory() as session:
        historical = IncidentRepository(session).get_by_id(UUID(incident_id))
        assert historical.status == "closed"
        assert historical.window_start == old_window
        assert historical.window_end == old_end
        assert len(historical.evidence_items) == evidence_count == old_evidence


def test_independent_metric_conditions_on_same_service_remain_separate(client) -> None:
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    events = []
    for minute in range(3):
        events.extend([
            _event(target, service, "metric", t + timedelta(minutes=minute), name="pg_connections_active", value=95, payload={"pool_max": 100}),
            _event(target, service, "metric", t + timedelta(minutes=minute), name="error_rate", value=.1),
        ])
    _store(factory, *events)
    result = _detect(api, target)
    assert len(result["created_incident_ids"]) == 2


def test_new_abnormal_telemetry_detected_after_5000_persisted_events(client) -> None:
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    fillers = [_event(target, service, "metric", t + timedelta(seconds=i), name="ordinary_gauge", value=1) for i in range(5001)]
    _store(factory, *fillers, _event(target, service, "service_health", t + timedelta(days=1), health_status="healthy"),
           _event(target, service, "service_health", t + timedelta(days=1, minutes=1), health_status="unhealthy"))
    result = _detect(api, target)
    assert len(result["created_incident_ids"]) == 1


def test_ongoing_incident_over_one_hour_does_not_duplicate(client) -> None:
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, _err(target, service, t), _err(target, service, t + timedelta(minutes=1)))
    first = _detect(api, target)
    _store(factory, _err(target, service, t + timedelta(hours=2)))
    result = _detect(api, target)
    assert result["created_incident_ids"] == []
    assert len(api.get("/api/v1/incidents", params={"target_id": str(target)}).json()) == 1


def _metric_samples(target, service, start, name, value):
    return [_event(target, service, "metric", start + timedelta(minutes=i), name=name,
                   value=value, payload={"pool_max": 100}) for i in range(3)]


@pytest.mark.parametrize("name,value,expected", [
    ("pg_connections_active", 92, "high"),
    ("pg_connections_active", 95, "critical"),
    ("error_rate", .07, "high"),
    ("error_rate_ratio", .10, "critical"),
])
def test_metric_severity_policy(client, name, value, expected):
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, *_metric_samples(target, service, t, name, value))
    incident_id = _detect(api, target)["created_incident_ids"][0]
    assert api.get(f"/api/v1/incidents/{incident_id}").json()["severity"] == expected


def test_metric_ongoing_updates_over_one_hour_and_escalates(client):
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, *_metric_samples(target, service, t, "pg_connections_active", 92))
    incident_id = _detect(api, target)["created_incident_ids"][0]
    _store(factory, *_metric_samples(target, service, t + timedelta(hours=2), "pg_connections_active", 97))
    result = _detect(api, target)
    assert result["created_incident_ids"] == []
    assert result["touched_incident_ids"] == [incident_id]
    assert result["evidence_added"] == 3
    assert api.get(f"/api/v1/incidents/{incident_id}").json()["severity"] == "critical"
    replay = _detect(api, target)
    assert replay["created_incident_ids"] == [] and replay["evidence_added"] == 0
    with factory() as session:
        incident = IncidentRepository(session).get_by_id(UUID(incident_id))
        assert len(incident.evidence_items) == 6
        assert {item.details["metric_name"] for item in incident.evidence_items} == {"pg_connections_active"}


def test_metric_specific_recovery_and_recurrence(client):
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, *_metric_samples(target, service, t, "pg_connections_active", 95),
           *_metric_samples(target, service, t, "error_rate", .10))
    ids = _detect(api, target)["created_incident_ids"]
    with factory() as session:
        by_metric = {IncidentRepository(session).get_by_id(UUID(i)).evidence_items[0].details["metric_name"]: i for i in ids}
    connections, errors = by_metric["pg_connections_active"], by_metric["error_rate"]
    _store(factory, _event(target, service, "service_health", t + timedelta(minutes=3), health_status="healthy"))
    _detect(api, target)
    assert all(api.get(f"/api/v1/incidents/{i}").json()["status"] == "open" for i in ids)
    _store(factory, *_metric_samples(target, service, t + timedelta(minutes=4), "pg_connections_active", 40))
    assert _detect(api, target)["created_incident_ids"] == []
    closed = api.get(f"/api/v1/incidents/{connections}").json()
    assert closed["status"] == "closed"
    assert api.get(f"/api/v1/incidents/{errors}").json()["status"] == "open"
    assert _detect(api, target)["created_incident_ids"] == []
    _store(factory, *_metric_samples(target, service, t + timedelta(minutes=7), "pg_connections_active", 95))
    created = _detect(api, target)["created_incident_ids"]
    assert len(created) == 1 and created[0] not in ids
    assert api.get(f"/api/v1/incidents/{connections}").json() == closed
    with factory() as session:
        assert len(IncidentRepository(session).get_by_id(UUID(connections)).evidence_items) == 3


def test_historical_correlated_error_logs_do_not_create_incidents_after_recovery(client):
    api, factory = client
    target, service = _seed(factory)
    t = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, _event(target, service, "service_health", t, health_status="healthy"),
           _event(target, service, "service_health", t + timedelta(minutes=1), health_status="unhealthy"),
           _err(target, service, t + timedelta(minutes=1)), _err(target, service, t + timedelta(minutes=2)))
    incident_id = _detect(api, target)["created_incident_ids"][0]
    _store(factory, _event(target, service, "service_health", t + timedelta(minutes=3), health_status="healthy"))
    for _ in range(2):
        result = _detect(api, target)
        assert result["created_incident_ids"] == [] and result["evidence_added"] == 0
    assert api.get(f"/api/v1/incidents/{incident_id}").json()["status"] == "closed"
    assert len(api.get("/api/v1/incidents", params={"target_id": str(target)}).json()) == 1


def test_concurrent_detection_and_target_service_isolation(client):
    api, factory = client
    target, service = _seed(factory)
    other_target, other_service = _seed(factory)
    with factory() as session:
        peer = ServiceRepository(session).create(target_id=target, name="peer").id
        session.commit()
    t = datetime(2026, 12, 21, tzinfo=UTC)
    _store(factory, *_metric_samples(target, service, t, "error_rate", .1),
           *_metric_samples(target, peer, t, "error_rate", .1),
           *_metric_samples(other_target, other_service, t, "error_rate", .1))
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda _: _detect(api, target), range(4)))
    assert sum(len(result["created_incident_ids"]) for result in results) == 2
    assert sum(result["evidence_added"] for result in results) == 6
    assert api.get("/api/v1/incidents", params={"target_id": str(other_target)}).json() == []
    assert set(item["affected_service_id"] for item in api.get("/api/v1/incidents", params={"target_id": str(target)}).json()) == {str(service), str(peer)}
    other_id = _detect(api, other_target)["created_incident_ids"][0]
    with factory() as session:
        other = IncidentRepository(session).get_by_id(UUID(other_id))
        assert all(item.telemetry_event.target_id == other_target and item.telemetry_event.service_id == other_service for item in other.evidence_items)
