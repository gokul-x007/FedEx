"""Phase 3A integration tests for POST /api/v1/telemetry/events."""

from __future__ import annotations

import os
from collections.abc import Generator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.api.telemetry import MAX_TELEMETRY_BATCH_SIZE, MAX_TELEMETRY_BODY_BYTES
from app.core.config import Settings
from app.db import (
    AuditEventRepository,
    ServiceRepository,
    TargetRepository,
    TelemetryEventRepository,
    get_db_session,
)
from app.db.session import DatabaseNotConfiguredError, dispose_engine
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"

ADMIN_DB_URL = os.getenv(
    "TEST_ADMIN_DATABASE_URL",
    "postgresql+psycopg://platform_dev:change_me_local_dev_only@localhost:5432/postgres",
)
TEST_DB_NAME = "platform_test_phase3a"
TEST_DB_URL = os.getenv(
    "TEST_INGEST_DATABASE_URL",
    f"postgresql+psycopg://platform_dev:change_me_local_dev_only@localhost:5432/{TEST_DB_NAME}",
)


@pytest.fixture(scope="module")
def ingestion_db_engine() -> Generator[Engine, None, None]:
    """Create an isolated disposable PostgreSQL DB at migration head for Phase 3A tests."""
    assert TEST_DB_NAME not in {"platform_internal", "postgres", "template0", "template1"}
    assert make_url(TEST_DB_URL).database == TEST_DB_NAME
    assert make_url(ADMIN_DB_URL).database == "postgres"
    admin_engine = create_engine(ADMIN_DB_URL, isolation_level="AUTOCOMMIT", future=True)
    with admin_engine.connect() as conn:
        assert conn.scalar(text("SELECT current_database()")) == "postgres"
        conn.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                f"WHERE datname = '{TEST_DB_NAME}' AND pid <> pg_backend_pid()"
            )
        )
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB_NAME}"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB_NAME}"))

    try:
        guard_engine = create_engine(TEST_DB_URL)
        try:
            with guard_engine.connect() as conn:
                assert conn.scalar(text("SELECT current_database()")) == TEST_DB_NAME
        finally:
            guard_engine.dispose()
        cfg = Config(str(ALEMBIC_INI))
        cfg.attributes["database_url"] = TEST_DB_URL
        command.upgrade(cfg, "head")

        engine = create_engine(TEST_DB_URL, future=True)
        try:
            yield engine
        finally:
            engine.dispose()
            dispose_engine()
    finally:
        with admin_engine.connect() as conn:
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    f"WHERE datname = '{TEST_DB_NAME}' AND pid <> pg_backend_pid()"
                )
            )
            conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB_NAME}"))
        admin_engine.dispose()


@pytest.fixture()
def api_client(ingestion_db_engine: Engine) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    """Provide a FastAPI TestClient wired to the isolated disposable DB."""
    factory = sessionmaker(bind=ingestion_db_engine, autoflush=False, expire_on_commit=False)
    app = create_app(Settings(_env_file=None, database_url=None))

    def _override_db() -> Generator[Session, None, None]:
        session = factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db_session] = _override_db
    with TestClient(app) as client:
        yield client, factory
    app.dependency_overrides.clear()


def _seed_target_and_service(
    factory: sessionmaker[Session],
    *,
    slug_prefix: str = "target",
    service_name: str = "shop-api",
) -> tuple[UUID, UUID]:
    with factory() as session:
        target = TargetRepository(session).create(
            slug=f"{slug_prefix}-{uuid4().hex[:8]}",
            name=f"Simulated {slug_prefix}",
        )
        service = ServiceRepository(session).create(target_id=target.id, name=service_name)
        session.commit()
        return target.id, service.id


def _metric_payload(
    target_id: UUID,
    service_id: UUID | None,
    *,
    event_id: UUID | None = None,
    value: float = 42.5,
    occurred_at: str = "2026-12-21T11:30:00+05:30",
) -> dict:
    data: dict = {
        "target_id": str(target_id),
        "event_type": "metric",
        "name": "pg_connections_active",
        "occurred_at": occurred_at,
        "observed_at": "2026-12-21T06:00:05Z",
        "source": "simulator:shop-api",
        "value": value,
        "unit": "connections",
        "provenance": {
            "is_simulated": True,
            "collector": "phase3a-test",
            "labels": {"env": "simulated"},
        },
        "payload": {"pool_max": 100},
    }
    if service_id is not None:
        data["service_id"] = str(service_id)
    if event_id is not None:
        data["event_id"] = str(event_id)
    return data


def test_ingest_single_valid_event_persists_and_audits(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, factory = api_client
    target_id, service_id = _seed_target_and_service(factory, slug_prefix="single")
    event_id = uuid4()

    response = client.post(
        "/api/v1/telemetry/events",
        json=_metric_payload(target_id, service_id, event_id=event_id, value=87.0),
        headers={"X-Request-ID": "req-ingest-01"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "accepted"
    assert body["request_id"] == "req-ingest-01"
    assert body["received_count"] == 1
    assert body["accepted_count"] == 1
    assert body["deduplicated_count"] == 0
    assert body["accepted_event_ids"] == [str(event_id)]
    assert body["deduplicated_event_ids"] == []

    # Confirm event and internal audit record are actually persisted in PostgreSQL.
    with factory() as session:
        stored = TelemetryEventRepository(session).get_by_event_id(event_id)
        assert stored is not None
        assert stored.target_id == target_id
        assert stored.service_id == service_id
        assert stored.numeric_value == 87.0
        assert stored.source == "simulator:shop-api"
        assert stored.is_simulated is True
        # +05:30 normalized to UTC (11:30 IST == 06:00 UTC).
        assert stored.occurred_at.astimezone(UTC) == datetime(2026, 12, 21, 6, 0, 0, tzinfo=UTC)

        summary = AuditEventRepository(session).summary()
        assert summary["internal_db_write"] >= 1
        assert summary["target_write_success"] == 0


def test_ingest_invalid_telemetry_payloads_rejected(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, factory = api_client
    target_id, service_id = _seed_target_and_service(factory, slug_prefix="invalid")

    # 1. Naive timestamp rejected
    naive = _metric_payload(target_id, service_id, occurred_at="2026-12-21T11:30:00")
    assert client.post("/api/v1/telemetry/events", json=naive).status_code == 422

    # 2. Non-numeric metric value rejected
    bad_metric = _metric_payload(target_id, service_id)
    bad_metric["value"] = "not-a-number"
    assert client.post("/api/v1/telemetry/events", json=bad_metric).status_code == 422

    # 3. Secret-bearing key in payload rejected
    secret_payload = _metric_payload(target_id, service_id)
    secret_payload["payload"] = {"password": "leak"}
    assert client.post("/api/v1/telemetry/events", json=secret_payload).status_code == 422

    # 4. Empty batch rejected
    assert client.post("/api/v1/telemetry/events", json={"events": []}).status_code == 422

    # 5. Oversized batch (> MAX_TELEMETRY_BATCH_SIZE) rejected
    oversized = {
        "events": [
            _metric_payload(target_id, service_id, event_id=uuid4())
            for _ in range(MAX_TELEMETRY_BATCH_SIZE + 1)
        ]
    }
    assert client.post("/api/v1/telemetry/events", json=oversized).status_code == 422

    # 6. Oversized Content-Length rejected with 413
    too_large = client.post(
        "/api/v1/telemetry/events",
        content=b"{}",
        headers={
            "Content-Type": "application/json",
            "Content-Length": str(MAX_TELEMETRY_BODY_BYTES + 1),
        },
    )
    assert too_large.status_code == 413

    with factory() as session:
        assert TelemetryEventRepository(session).list_by_target(target_id) == []


def test_ingest_unknown_target_rejected(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api_client
    unknown_target = uuid4()

    response = client.post(
        "/api/v1/telemetry/events",
        json=_metric_payload(unknown_target, None),
    )

    assert response.status_code == 404
    assert str(unknown_target) in response.json()["detail"]


def test_ingest_invalid_target_service_relationship_rejected(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, factory = api_client
    target_a, _ = _seed_target_and_service(factory, slug_prefix="rel-a", service_name="svc-a")
    _, service_b = _seed_target_and_service(factory, slug_prefix="rel-b", service_name="svc-b")

    # Cross-target service_id -> 422
    cross = client.post(
        "/api/v1/telemetry/events",
        json=_metric_payload(target_a, service_b),
    )
    assert cross.status_code == 422

    # Non-existent service_id -> 404
    missing_svc = client.post(
        "/api/v1/telemetry/events",
        json=_metric_payload(target_a, uuid4()),
    )
    assert missing_svc.status_code == 404

    with factory() as session:
        assert TelemetryEventRepository(session).list_by_target(target_a) == []


def test_ingest_batch_multiple_event_types_persists_atomically(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, factory = api_client
    target_id, service_id = _seed_target_and_service(factory, slug_prefix="multi")
    now = datetime(2026, 12, 21, 6, 0, 0, tzinfo=UTC)
    ist = timezone(timedelta(hours=5, minutes=30))

    ids = [uuid4() for _ in range(6)]
    batch = {
        "events": [
            _metric_payload(target_id, service_id, event_id=ids[0], value=99.0),
            {
                "event_id": str(ids[1]),
                "target_id": str(target_id),
                "service_id": str(service_id),
                "event_type": "log",
                "name": "app_error_log",
                "occurred_at": now.isoformat(),
                "source": "simulator:shop-api",
                "message": "psycopg2.OperationalError: remaining connection slots are reserved",
                "level": "ERROR",
                "trace_id": "trace-abc-123",
                "provenance": {"is_simulated": True, "collector": "log-reader"},
            },
            {
                "event_id": str(ids[2]),
                "target_id": str(target_id),
                "service_id": str(service_id),
                "event_type": "trace",
                "name": "POST /checkout",
                "occurred_at": now.isoformat(),
                "source": "simulator:otel",
                "trace_id": "trace-abc-123",
                "span_id": "span-001",
                "parent_span_id": "span-000",
                "duration_ms": 1520.4,
                "status": "ERROR",
                "upstream_service": "shop-api",
                "downstream_service": "shop-db",
                "provenance": {"is_simulated": True, "collector": "otel-reader"},
            },
            {
                "event_id": str(ids[3]),
                "target_id": str(target_id),
                "service_id": str(service_id),
                "event_type": "heartbeat",
                "name": "shop_api_heartbeat",
                "occurred_at": now.astimezone(ist).isoformat(),
                "source": "simulator:heartbeat",
                "alive": True,
                "interval_seconds": 10.0,
                "sequence": 42,
                "provenance": {"is_simulated": True},
            },
            {
                "event_id": str(ids[4]),
                "target_id": str(target_id),
                "service_id": str(service_id),
                "event_type": "service_health",
                "name": "readiness",
                "occurred_at": now.isoformat(),
                "source": "simulator:health",
                "health_status": "degraded",
                "latency_ms": 310.0,
                "details": "DB pool saturated",
                "provenance": {"is_simulated": True},
            },
            {
                "event_id": str(ids[5]),
                "target_id": str(target_id),
                "event_type": "change",
                "name": "pool_config_change",
                "occurred_at": now.isoformat(),
                "source": "simulator:changes",
                "change_type": "config_change",
                "summary": "Reduced max_connections from 100 to 10",
                "actor": "external-injector",
                "provenance": {"is_simulated": True},
            },
        ]
    }

    response = client.post("/api/v1/telemetry/events", json=batch)

    assert response.status_code == 201
    body = response.json()
    assert body["received_count"] == 6
    assert body["accepted_count"] == 6
    assert body["deduplicated_count"] == 0
    assert body["accepted_event_ids"] == [str(eid) for eid in ids]

    with factory() as session:
        rows = TelemetryEventRepository(session).list_by_target(target_id)
        assert len(rows) == 6
        assert {r.event_type for r in rows} == {
            "metric",
            "log",
            "trace",
            "heartbeat",
            "service_health",
            "change",
        }


def test_ingest_batch_atomicity_rolls_back_all_on_partial_failure(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, factory = api_client
    target_a, service_a = _seed_target_and_service(factory, slug_prefix="atomic-a", service_name="svc-a")
    _, service_b = _seed_target_and_service(factory, slug_prefix="atomic-b", service_name="svc-b")

    first_valid_id = uuid4()
    batch = {
        "events": [
            _metric_payload(target_a, service_a, event_id=first_valid_id, value=10.0),
            # Second event violates target/service ownership -> whole batch must roll back.
            _metric_payload(target_a, service_b, event_id=uuid4(), value=20.0),
        ]
    }

    response = client.post("/api/v1/telemetry/events", json=batch)
    assert response.status_code == 422

    with factory() as session:
        repo = TelemetryEventRepository(session)
        assert repo.get_by_event_id(first_valid_id) is None
        assert repo.list_by_target(target_a) == []


def test_ingest_idempotency_and_cross_target_event_id_conflict(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, factory = api_client
    target_a, service_a = _seed_target_and_service(factory, slug_prefix="idem-a")
    target_b, service_b = _seed_target_and_service(factory, slug_prefix="idem-b")

    shared_id = uuid4()
    first = client.post(
        "/api/v1/telemetry/events",
        json=_metric_payload(target_a, service_a, event_id=shared_id, value=55.0),
    )
    assert first.status_code == 201
    assert first.json()["accepted_count"] == 1

    # Replay same event_id for same target -> 200 OK, deduplicated, no second DB row.
    replay = client.post(
        "/api/v1/telemetry/events",
        json=_metric_payload(target_a, service_a, event_id=shared_id, value=55.0),
    )
    assert replay.status_code == 200
    replay_body = replay.json()
    assert replay_body["accepted_count"] == 0
    assert replay_body["deduplicated_count"] == 1
    assert replay_body["deduplicated_event_ids"] == [str(shared_id)]

    # Reusing an existing event_id under a different target must fail cleanly (422).
    cross_target = client.post(
        "/api/v1/telemetry/events",
        json=_metric_payload(target_b, service_b, event_id=shared_id, value=60.0),
    )
    assert cross_target.status_code == 422

    with factory() as session:
        assert len(TelemetryEventRepository(session).list_by_target(target_a)) == 1
        assert TelemetryEventRepository(session).list_by_target(target_b) == []


def test_ingest_database_failure_returns_503_without_leaking_secrets(
    api_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    target_id, service_id = _seed_target_and_service(factory, slug_prefix="dbfail")

    def _fail_commit(self: Session) -> None:
        raise OperationalError(
            "SELECT 1",
            {},
            Exception("postgresql+psycopg://secret_user:secret_pass@db:5432/platform_internal"),
        )

    monkeypatch.setattr(Session, "commit", _fail_commit)

    response = client.post(
        "/api/v1/telemetry/events",
        json=_metric_payload(target_id, service_id, event_id=uuid4()),
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Internal database is unavailable."
    assert "secret_user" not in response.text
    assert "secret_pass" not in response.text

    # Explicitly exercise the same dependency failure that occurs when DATABASE_URL
    # is absent; test runs may have a compose-provided DATABASE_URL in process env.
    unconfigured_app = create_app(Settings(_env_file=None, database_url=None))
    def _unconfigured_session():
        raise DatabaseNotConfiguredError("Internal platform database URL is not configured.")
    unconfigured_app.dependency_overrides[get_db_session] = _unconfigured_session
    with TestClient(unconfigured_app) as unconfigured_client:
        res = unconfigured_client.post(
            "/api/v1/telemetry/events",
            json=_metric_payload(target_id, service_id, event_id=uuid4()),
        )
        assert res.status_code == 503
        assert res.json()["detail"] == "Internal database is unavailable."


def test_ingest_chunked_stream_enforces_byte_limit_without_content_length(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    import json

    client, factory = api_client
    target_id, service_id = _seed_target_and_service(factory, slug_prefix="chunked")

    # 1. Valid streamed request without Content-Length succeeds.
    valid_id = uuid4()
    valid_bytes = json.dumps(_metric_payload(target_id, service_id, event_id=valid_id)).encode("utf-8")
    mid = len(valid_bytes) // 2

    def _valid_stream():
        yield valid_bytes[:mid]
        yield valid_bytes[mid:]

    ok_res = client.post(
        "/api/v1/telemetry/events",
        content=_valid_stream(),
        headers={"Content-Type": "application/json"},
    )
    assert ok_res.status_code == 201
    assert ok_res.json()["accepted_event_ids"] == [str(valid_id)]

    # 2. Oversized streamed request without Content-Length aborts with 413.
    chunks_yielded = 0
    chunk = b"a" * 65_536  # 64 KiB

    def _oversized_stream():
        nonlocal chunks_yielded
        for _ in range(32):  # Up to 2 MiB; must abort just past 1 MiB
            chunks_yielded += 1
            yield chunk

    oversized_res = client.post(
        "/api/v1/telemetry/events",
        content=_oversized_stream(),
        headers={"Content-Type": "application/json"},
    )
    assert oversized_res.status_code == 413
    assert str(MAX_TELEMETRY_BODY_BYTES) in oversized_res.json()["detail"]

    # 3. Verify _parse_bounded_telemetry_payload aborts incremental streaming early (before buffering 2 MiB).
    import asyncio
    from fastapi import HTTPException
    from starlette.requests import Request as StarletteRequest
    from app.api.telemetry import _parse_bounded_telemetry_payload

    consumed = 0

    async def _receive():
        nonlocal consumed
        if consumed < 32:
            consumed += 1
            return {"type": "http.request", "body": chunk, "more_body": consumed < 32}
        return {"type": "http.request", "body": b"", "more_body": False}

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/telemetry/events",
        "headers": [(b"content-type", b"application/json")],
    }
    fake_request = StarletteRequest(scope, receive=_receive)

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(_parse_bounded_telemetry_payload(fake_request))
    assert exc_info.value.status_code == 413
    # 16 * 64 KiB == 1 MiB; chunk 17 crosses the limit and aborts immediately.
    assert consumed == 17
