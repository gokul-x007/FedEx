"""Phase 2 integration tests for PostgreSQL schema, Alembic migrations, repositories, and safety."""

from __future__ import annotations

import os
from collections.abc import Callable, Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db import models as orm_models
from app.db import repositories as repo_module
from app.db.base import Base
from app.db.repositories import (
    ApprovalDecisionRepository,
    AuditEventRepository,
    DependencyEdgeRepository,
    EvidenceRepository,
    HypothesisRepository,
    IncidentRepository,
    RelationshipIntegrityError,
    RecordNotFoundError,
    ReportRepository,
    ServiceRepository,
    TargetRepository,
    TelemetryEventRepository,
)
from app.db.session import check_database_connectivity, dispose_engine
from app.main import create_app
from app.models.telemetry import MetricEvent, TelemetryProvenance

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"

ADMIN_DB_URL = os.getenv(
    "TEST_ADMIN_DATABASE_URL",
    "postgresql+psycopg://platform_dev:change_me_local_dev_only@localhost:5432/postgres",
)
TEST_DB_NAME = "platform_test_phase2"
TEST_DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    f"postgresql+psycopg://platform_dev:change_me_local_dev_only@localhost:5432/{TEST_DB_NAME}",
)

EXPECTED_TABLES = {
    "targets",
    "services",
    "telemetry_events",
    "dependency_edges",
    "incidents",
    "hypotheses",
    "evidence",
    "reports",
    "audit_events",
    "approval_decisions",
}

FORBIDDEN_GROUND_TRUTH_TOKENS = (
    "ground_truth",
    "true_cause",
    "expected_cause",
    "expected_label",
    "scenario_label",
)

FORBIDDEN_MUTATION_METHOD_NAMES = (
    "execute_sql",
    "raw_sql",
    "run_shell",
    "shell",
    "mutate",
    "restart_service",
    "deploy",
    "trigger_failure",
    "http_request",
    "send_command",
)


def _make_alembic_config(db_url: str) -> Config:
    expected = make_url(db_url).database
    assert expected in {TEST_DB_NAME, "platform_test_phase2_preflight"}
    guard_engine = create_engine(db_url)
    try:
        with guard_engine.connect() as conn:
            assert conn.scalar(text("SELECT current_database()")) == expected
    finally:
        guard_engine.dispose()
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["database_url"] = db_url
    return cfg


@pytest.fixture(scope="module")
def test_db_engine() -> Generator[Engine, None, None]:
    """Create an isolated PostgreSQL test database, verify Alembic up/down/up, and drop on exit."""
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
        alembic_cfg = _make_alembic_config(TEST_DB_URL)
        command.upgrade(alembic_cfg, "head")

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
def db_session(test_db_engine: Engine) -> Generator[Session, None, None]:
    """Provide a transactional session rolled back after each test for isolation."""
    connection = test_db_engine.connect()
    transaction = connection.begin()
    session_factory = sessionmaker(bind=connection, autoflush=False, expire_on_commit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


def test_alembic_schema_and_downgrade_upgrade_cycle(test_db_engine: Engine) -> None:
    inspector = inspect(test_db_engine)
    tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(tables)

    # Verify clean downgrade to base removes all 10 tables, then re-upgrade restores them.
    alembic_cfg = _make_alembic_config(TEST_DB_URL)
    test_db_engine.dispose()
    command.downgrade(alembic_cfg, "base")

    with test_db_engine.connect() as conn:
        after_down = set(inspect(conn).get_table_names())
    assert EXPECTED_TABLES.isdisjoint(after_down)

    command.upgrade(alembic_cfg, "head")
    with test_db_engine.connect() as conn:
        after_up = set(inspect(conn).get_table_names())
    assert EXPECTED_TABLES.issubset(after_up)


def test_migration_0002_preflight_aborts_and_preserves_legacy_data() -> None:
    """Ensure migration 0002 aborts before DDL and preserves inconsistent 0001 rows."""
    preflight_db_name = "platform_test_phase2_preflight"
    assert preflight_db_name not in {"platform_internal", "postgres", "template0", "template1"}
    preflight_db_url = os.getenv(
        "TEST_PREFLIGHT_DATABASE_URL",
        f"postgresql+psycopg://platform_dev:change_me_local_dev_only@localhost:5432/{preflight_db_name}",
    )
    assert preflight_db_url.rsplit("/", 1)[-1] == preflight_db_name

    assert make_url(ADMIN_DB_URL).database == "postgres"
    admin_engine = create_engine(ADMIN_DB_URL, isolation_level="AUTOCOMMIT", future=True)
    with admin_engine.connect() as conn:
        assert conn.scalar(text("SELECT current_database()")) == "postgres"
        conn.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                f"WHERE datname = '{preflight_db_name}' AND pid <> pg_backend_pid()"
            )
        )
        conn.execute(text(f"DROP DATABASE IF EXISTS {preflight_db_name}"))
        conn.execute(text(f"CREATE DATABASE {preflight_db_name}"))

    preflight_engine = create_engine(preflight_db_url, future=True)
    try:
        alembic_cfg = _make_alembic_config(preflight_db_url)
        command.upgrade(alembic_cfg, "0001_initial_schema")

        now = datetime(2026, 12, 19, 6, 0, 0, tzinfo=UTC)
        target_a_id = uuid4()
        target_b_id = uuid4()
        service_b_id = uuid4()
        telemetry_row_id = uuid4()
        telemetry_event_id = uuid4()

        with preflight_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO targets (id, slug, name, environment, is_simulated, created_at, updated_at) "
                    "VALUES (:id, :slug, :name, 'simulated', true, :ts, :ts)"
                ),
                [
                    {"id": target_a_id, "slug": "legacy-a", "name": "Legacy A", "ts": now},
                    {"id": target_b_id, "slug": "legacy-b", "name": "Legacy B", "ts": now},
                ],
            )
            conn.execute(
                text(
                    "INSERT INTO services (id, target_id, name, service_type, created_at, updated_at) "
                    "VALUES (:id, :target_id, 'svc-b', 'service', :ts, :ts)"
                ),
                {"id": service_b_id, "target_id": target_b_id, "ts": now},
            )
            # Deliberate cross-target mismatch allowed by 0001 but rejected by 0002 preflight.
            conn.execute(
                text(
                    "INSERT INTO telemetry_events "
                    "(id, event_id, target_id, service_id, event_type, name, occurred_at, observed_at, "
                    "source, is_simulated, provenance, payload, created_at, updated_at) "
                    "VALUES (:id, :event_id, :target_id, :service_id, 'metric', 'legacy_metric', "
                    ":ts, :ts, 'legacy-test', true, '{}'::jsonb, '{}'::jsonb, :ts, :ts)"
                ),
                {
                    "id": telemetry_row_id,
                    "event_id": telemetry_event_id,
                    "target_id": target_a_id,
                    "service_id": service_b_id,
                    "ts": now,
                },
            )

        with pytest.raises(Exception, match="telemetry event service target mismatch"):
            command.upgrade(alembic_cfg, "0002_integrity_hardening")

        with preflight_engine.connect() as conn:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert version == "0001_initial_schema"

            row = conn.execute(
                text(
                    "SELECT target_id, service_id FROM telemetry_events WHERE id = :id"
                ),
                {"id": telemetry_row_id},
            ).one()
            assert row.target_id == target_a_id
            assert row.service_id == service_b_id

            inspector = inspect(conn)
            hyp_cols = {col["name"] for col in inspector.get_columns("hypotheses")}
            ev_cols = {col["name"] for col in inspector.get_columns("evidence")}
            assert "target_id" not in hyp_cols
            assert "target_id" not in ev_cols
    finally:
        preflight_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    f"WHERE datname = '{preflight_db_name}' AND pid <> pg_backend_pid()"
                )
            )
            conn.execute(text(f"DROP DATABASE IF EXISTS {preflight_db_name}"))
        admin_engine.dispose()


def test_database_connectivity_and_health_connected(test_db_engine: Engine) -> None:
    settings = Settings(_env_file=None, database_url=TEST_DB_URL)
    assert check_database_connectivity(settings) == "connected"

    app = create_app(settings)
    client = TestClient(app)
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["phase"] == 6
    assert body["database_status"] == "connected"
    assert "change_me_local_dev_only" not in response.text
    dispose_engine()


def test_repositories_full_crud_and_relationships(db_session: Session) -> None:
    now = datetime(2026, 12, 19, 6, 0, 0, tzinfo=UTC)

    targets = TargetRepository(db_session)
    services = ServiceRepository(db_session)
    telemetry = TelemetryEventRepository(db_session)
    edges = DependencyEdgeRepository(db_session)
    incidents = IncidentRepository(db_session)
    hypotheses = HypothesisRepository(db_session)
    evidence_repo = EvidenceRepository(db_session)
    reports = ReportRepository(db_session)
    audits = AuditEventRepository(db_session)
    approvals = ApprovalDecisionRepository(db_session)

    # Target & services
    target = targets.create(slug=f"target-{uuid4().hex[:8]}", name="Target A (Test)")
    assert targets.get_by_id(target.id) is not None
    assert targets.get_by_slug(target.slug) is not None
    assert targets.get_by_id(uuid4()) is None

    api_svc = services.create(target_id=target.id, name="shop-api", expected_heartbeat_seconds=10.0)
    db_svc = services.create(target_id=target.id, name="shop-db", service_type="database")
    assert len(services.list_by_target(target.id)) == 2
    assert services.get_by_target_and_name(target.id, "shop-api") == api_svc

    # Telemetry event from validated Pydantic contract
    metric_contract = MetricEvent(
        target_id=target.id,
        service_id=db_svc.id,
        name="pg_active_connections",
        occurred_at=now,
        observed_at=now + timedelta(seconds=1),
        source="simulator:test",
        value=98.0,
        unit="connections",
        provenance=TelemetryProvenance(is_simulated=True, collector="test"),
        payload={"max_connections": 100},
    )
    tel_rec = telemetry.create_from_contract(metric_contract)
    assert telemetry.get_by_event_id(metric_contract.event_id) == tel_rec
    assert len(telemetry.list_by_target(target.id, event_type="metric")) == 1
    assert telemetry.list_by_target(target.id, event_type="log") == []

    # Dependency edge
    edge = edges.create(
        target_id=target.id,
        source_service_id=api_svc.id,
        destination_service_id=db_svc.id,
        observed_at=now,
        provenance="otel_trace",
        evidence_source="trace-123",
        confidence=0.95,
    )
    assert edges.get_by_id(edge.id) == edge
    assert len(edges.list_by_target(target.id)) == 1

    # Incident lifecycle
    incident = incidents.create(
        target_id=target.id,
        title="Elevated checkout latency",
        window_start=now - timedelta(minutes=5),
        window_end=now + timedelta(minutes=5),
        correlation_id="corr-phase2-01",
    )
    assert incidents.get_by_id(incident.id) == incident
    incidents.update_status(incident.id, "analyzing")
    assert incident.status == "analyzing"
    with pytest.raises(RecordNotFoundError):
        incidents.update_status(uuid4(), "closed")

    # Hypothesis & Evidence
    hyp = hypotheses.create(
        incident_id=incident.id,
        suspected_service_id=db_svc.id,
        title="Database connection exhaustion",
        category="resource_exhaustion",
        raw_score=0.82,
        component_scores={"metric_correlation": 0.9},
    )
    hypotheses.update_status(hyp.id, "supported")
    assert len(hypotheses.list_by_incident(incident.id)) == 1

    ev = evidence_repo.create(
        incident_id=incident.id,
        hypothesis_id=hyp.id,
        telemetry_event_id=tel_rec.id,
        stance="supporting",
        summary="Active connections reached 98/100",
        observed_at=now,
    )
    assert evidence_repo.get_by_id(ev.id) == ev
    assert len(evidence_repo.list_by_incident(incident.id)) == 1
    assert len(evidence_repo.list_by_hypothesis(hyp.id)) == 1

    # Report
    report = reports.create(
        incident_id=incident.id,
        version=1,
        diagnosis_status="inconclusive",
        selected_cause=None,
        selected_hypothesis_id=hyp.id,
        confidence_score=0.55,
        formula_version="v1.0",
        supporting_evidence_ids=[str(ev.id)],
        is_simulated=True,
    )
    assert reports.get_latest_by_incident(incident.id) == report
    assert len(reports.list_by_incident(incident.id)) == 1

    # Audit events: strictly separate target ops vs platform-internal writes
    audits.record(
        scope="target_operation",
        category="target_read_attempt",
        operation="read_metrics",
        allowed=True,
        occurred_at=now,
        incident_id=incident.id,
        target_id=target.id,
        adapter_name="test-ro-adapter",
    )
    audits.record(
        scope="target_operation",
        category="target_read_success",
        operation="read_metrics",
        allowed=True,
        occurred_at=now,
        incident_id=incident.id,
        target_id=target.id,
        adapter_name="test-ro-adapter",
    )
    audits.record(
        scope="target_operation",
        category="target_write_blocked",
        operation="execute_sql",
        allowed=False,
        occurred_at=now,
        incident_id=incident.id,
        target_id=target.id,
        adapter_name="test-ro-adapter",
    )
    audits.record(
        scope="platform_internal",
        category="internal_db_write",
        operation="insert_report",
        allowed=True,
        occurred_at=now,
        incident_id=incident.id,
        target_id=target.id,
    )
    summary = audits.summary(incident_id=incident.id)
    assert summary == {
        "target_read_attempt": 1,
        "target_read_success": 1,
        "target_read_failure": 0,
        "target_write_blocked": 1,
        "target_write_success": 0,
        "internal_db_write": 1,
    }

    # Approval decision (record-keeping only)
    decision = approvals.record(
        incident_id=incident.id,
        report_id=report.id,
        package_version="1.0",
        decision="deferred",
        approver="reviewer@example.invalid",
        rationale="Awaiting Phase 5 investigation verification",
        decided_at=now,
    )
    assert approvals.get_by_id(decision.id) == decision
    assert len(approvals.list_by_incident(incident.id)) == 1

    # Missing record handling on delete
    with pytest.raises(RecordNotFoundError):
        targets.delete(uuid4())


def test_constraints_reject_invalid_data(db_session: Session) -> None:
    now = datetime(2026, 12, 19, 6, 0, 0, tzinfo=UTC)
    targets = TargetRepository(db_session)
    services = ServiceRepository(db_session)
    edges = DependencyEdgeRepository(db_session)

    target = targets.create(slug=f"constraints-{uuid4().hex[:8]}", name="Constraints Target")
    svc = services.create(target_id=target.id, name="solo-svc")

    # Self-loop dependency edge must fail CHECK constraint
    with pytest.raises(IntegrityError):
        edges.create(
            target_id=target.id,
            source_service_id=svc.id,
            destination_service_id=svc.id,
            observed_at=now,
            provenance="otel_trace",
            evidence_source="trace-self",
        )
    db_session.rollback()

    # Duplicate service name within the same target must fail UNIQUE constraint
    target2 = targets.create(slug=f"constraints-dup-{uuid4().hex[:8]}", name="Dup Target")
    services.create(target_id=target2.id, name="dup-svc")
    with pytest.raises(IntegrityError):
        services.create(target_id=target2.id, name="dup-svc")
    db_session.rollback()


def test_repository_rejects_cross_record_relationships(db_session: Session) -> None:
    now = datetime(2026, 12, 19, 6, 0, 0, tzinfo=UTC)
    targets = TargetRepository(db_session)
    services = ServiceRepository(db_session)
    telemetry = TelemetryEventRepository(db_session)
    edges = DependencyEdgeRepository(db_session)
    incidents = IncidentRepository(db_session)
    hypotheses = HypothesisRepository(db_session)
    evidence_repo = EvidenceRepository(db_session)
    reports = ReportRepository(db_session)
    approvals = ApprovalDecisionRepository(db_session)
    audits = AuditEventRepository(db_session)

    first = targets.create(slug=f"integrity-a-{uuid4().hex[:8]}", name="Integrity A")
    second = targets.create(slug=f"integrity-b-{uuid4().hex[:8]}", name="Integrity B")
    first_service = services.create(target_id=first.id, name="first-service")
    second_service = services.create(target_id=second.id, name="second-service")
    first_incident = incidents.create(target_id=first.id, title="First", window_start=now)
    second_incident = incidents.create(target_id=second.id, title="Second", window_start=now)
    first_hypothesis = hypotheses.create(
        incident_id=first_incident.id, title="First hypothesis", category="test",
    )
    second_hypothesis = hypotheses.create(
        incident_id=second_incident.id, title="Second hypothesis", category="test",
    )
    second_report = reports.create(
        incident_id=second_incident.id, diagnosis_status="inconclusive", formula_version="v1",
    )
    second_event = telemetry.create_from_contract(MetricEvent(
        target_id=second.id, service_id=second_service.id, name="metric", occurred_at=now,
        observed_at=now, source="test", value=1.0,
        provenance=TelemetryProvenance(is_simulated=True, collector="test"),
    ))

    with pytest.raises(RelationshipIntegrityError):
        telemetry.create_from_contract(MetricEvent(
            target_id=first.id, service_id=second_service.id, name="wrong-target-metric",
            occurred_at=now, observed_at=now, source="test", value=1.0,
            provenance=TelemetryProvenance(is_simulated=True, collector="test"),
        ))
    with pytest.raises(RelationshipIntegrityError):
        edges.create(
            target_id=first.id,
            source_service_id=first_service.id,
            destination_service_id=second_service.id,
            observed_at=now,
            provenance="test",
            evidence_source="test",
        )
    with pytest.raises(RelationshipIntegrityError):
        hypotheses.create(
            incident_id=first_incident.id,
            suspected_service_id=second_service.id,
            title="Wrong target service",
            category="test",
        )
    with pytest.raises(RelationshipIntegrityError):
        reports.create(
            incident_id=first_incident.id,
            diagnosis_status="inconclusive",
            formula_version="v1",
            selected_hypothesis_id=second_hypothesis.id,
        )
    with pytest.raises(RelationshipIntegrityError):
        evidence_repo.create(
            incident_id=first_incident.id,
            hypothesis_id=second_hypothesis.id,
            stance="supporting",
            summary="wrong hypothesis",
            observed_at=now,
        )
    with pytest.raises(RelationshipIntegrityError):
        evidence_repo.create(
            incident_id=first_incident.id,
            telemetry_event_id=second_event.id,
            stance="supporting",
            summary="wrong telemetry",
            observed_at=now,
        )
    with pytest.raises(RelationshipIntegrityError):
        approvals.record(
            incident_id=first_incident.id,
            report_id=second_report.id,
            package_version="v1",
            decision="deferred",
            approver="reviewer@example.invalid",
            decided_at=now,
        )
    with pytest.raises(RelationshipIntegrityError):
        audits.record(
            incident_id=first_incident.id,
            target_id=second.id,
            scope="target_operation",
            category="target_read_attempt",
            operation="read",
            allowed=True,
            occurred_at=now,
        )
    with pytest.raises(RelationshipIntegrityError):
        incidents.create(
            target_id=first.id,
            title="Invalid window",
            window_start=now,
            window_end=now - timedelta(seconds=1),
        )

    audit = audits.record(
        incident_id=first_incident.id,
        scope="platform_internal",
        category="internal_db_write",
        operation="write",
        allowed=True,
        occurred_at=now,
    )
    assert audit.target_id == first.id
    assert first_hypothesis.target_id == first.id
    assert first_service.target_id == first.id


def test_database_constraints_reject_cross_record_relationships(db_session: Session) -> None:
    """Exercise the database constraints by mutating valid ORM rows directly."""
    now = datetime(2026, 12, 19, 6, 0, 0, tzinfo=UTC)
    targets = TargetRepository(db_session)
    services = ServiceRepository(db_session)
    telemetry = TelemetryEventRepository(db_session)
    edges = DependencyEdgeRepository(db_session)
    incidents = IncidentRepository(db_session)
    hypotheses = HypothesisRepository(db_session)
    evidence_repo = EvidenceRepository(db_session)
    reports = ReportRepository(db_session)
    approvals = ApprovalDecisionRepository(db_session)
    audits = AuditEventRepository(db_session)
    first = targets.create(slug=f"direct-a-{uuid4().hex[:8]}", name="Direct A")
    second = targets.create(slug=f"direct-b-{uuid4().hex[:8]}", name="Direct B")
    first_service = services.create(target_id=first.id, name="first-service")
    first_peer = services.create(target_id=first.id, name="first-peer")
    second_service = services.create(target_id=second.id, name="second-service")
    first_event = telemetry.create_from_contract(MetricEvent(
        target_id=first.id, service_id=first_service.id, name="first_metric", occurred_at=now,
        observed_at=now, source="test", value=1.0,
        provenance=TelemetryProvenance(is_simulated=True, collector="test"),
    ))
    second_event = telemetry.create_from_contract(MetricEvent(
        target_id=second.id, service_id=second_service.id, name="second_metric", occurred_at=now,
        observed_at=now, source="test", value=1.0,
        provenance=TelemetryProvenance(is_simulated=True, collector="test"),
    ))
    edge = edges.create(target_id=first.id, source_service_id=first_service.id, destination_service_id=first_peer.id, observed_at=now, provenance="test", evidence_source="test")
    first_incident = incidents.create(target_id=first.id, title="First", window_start=now)
    second_incident = incidents.create(target_id=second.id, title="Second", window_start=now)
    first_hypothesis = hypotheses.create(incident_id=first_incident.id, suspected_service_id=first_service.id, title="First hypothesis", category="test")
    second_hypothesis = hypotheses.create(incident_id=second_incident.id, suspected_service_id=second_service.id, title="Second hypothesis", category="test")
    evidence = evidence_repo.create(incident_id=first_incident.id, hypothesis_id=first_hypothesis.id, telemetry_event_id=first_event.id, stance="supporting", summary="evidence", observed_at=now)
    report = reports.create(incident_id=first_incident.id, diagnosis_status="inconclusive", formula_version="v1", selected_hypothesis_id=first_hypothesis.id)
    second_report = reports.create(incident_id=second_incident.id, diagnosis_status="inconclusive", formula_version="v1", selected_hypothesis_id=second_hypothesis.id)
    approval = approvals.record(incident_id=first_incident.id, report_id=report.id, package_version="v1", decision="deferred", approver="reviewer@example.invalid", decided_at=now)
    audit = audits.record(incident_id=first_incident.id, target_id=first.id, scope="target_operation", category="target_read_attempt", operation="read", allowed=True, occurred_at=now)

    def assert_rejected(change: Callable[[], None]) -> None:
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                change()
                db_session.flush()
        db_session.expire_all()

    assert_rejected(lambda: setattr(first_event, "target_id", second.id))
    assert_rejected(lambda: setattr(edge, "target_id", second.id))
    assert_rejected(lambda: setattr(first_hypothesis, "suspected_service_id", second_service.id))
    assert_rejected(lambda: setattr(evidence, "telemetry_event_id", second_event.id))
    assert_rejected(lambda: setattr(evidence, "hypothesis_id", second_hypothesis.id))
    assert_rejected(lambda: setattr(report, "selected_hypothesis_id", second_hypothesis.id))
    assert_rejected(lambda: setattr(approval, "report_id", second_report.id))
    assert_rejected(lambda: setattr(audit, "target_id", second.id))
    assert_rejected(lambda: setattr(first_incident, "window_end", now - timedelta(seconds=1)))


def test_integrity_constraints_preserve_optional_delete_semantics(db_session: Session) -> None:
    now = datetime(2026, 12, 19, 6, 0, 0, tzinfo=UTC)
    targets = TargetRepository(db_session)
    services = ServiceRepository(db_session)
    telemetry = TelemetryEventRepository(db_session)
    incidents = IncidentRepository(db_session)
    hypotheses = HypothesisRepository(db_session)
    evidence_repo = EvidenceRepository(db_session)
    reports = ReportRepository(db_session)
    approvals = ApprovalDecisionRepository(db_session)
    audits = AuditEventRepository(db_session)
    target = targets.create(slug=f"delete-{uuid4().hex[:8]}", name="Delete semantics")
    service = services.create(target_id=target.id, name="optional-service")
    event = telemetry.create_from_contract(MetricEvent(
        target_id=target.id, service_id=service.id, name="metric", occurred_at=now,
        observed_at=now, source="test", value=1.0,
        provenance=TelemetryProvenance(is_simulated=True, collector="test"),
    ))
    incident = incidents.create(target_id=target.id, title="Delete test", window_start=now)
    hypothesis = hypotheses.create(incident_id=incident.id, suspected_service_id=service.id, title="Optional hypothesis", category="test")
    evidence = evidence_repo.create(incident_id=incident.id, hypothesis_id=hypothesis.id, telemetry_event_id=event.id, stance="supporting", summary="evidence", observed_at=now)
    report = reports.create(incident_id=incident.id, diagnosis_status="inconclusive", formula_version="v1", selected_hypothesis_id=hypothesis.id)
    approval = approvals.record(incident_id=incident.id, report_id=report.id, package_version="v1", decision="deferred", approver="reviewer@example.invalid", decided_at=now)
    audit = audits.record(incident_id=incident.id, target_id=target.id, scope="target_operation", category="target_read_attempt", operation="read", allowed=True, occurred_at=now)

    db_session.delete(service)
    db_session.flush()
    db_session.refresh(event)
    db_session.refresh(hypothesis)
    assert event.service_id is None
    assert hypothesis.suspected_service_id is None
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.delete(event)
            db_session.flush()

    # Verify SET NULL behavior for optional links without rolling back prior assertions.
    db_session.delete(report)
    db_session.flush()
    db_session.refresh(approval)
    assert approval.report_id is None

    hypothesis = hypotheses.get_by_id(hypothesis.id)
    evidence = evidence_repo.get_by_id(evidence.id)
    assert hypothesis is not None and evidence is not None
    db_session.delete(hypothesis)
    db_session.flush()
    db_session.refresh(evidence)
    assert evidence.hypothesis_id is None

    db_session.delete(incident)
    db_session.flush()
    db_session.refresh(audit)
    assert audit.incident_id is None
    assert audit.target_id == target.id

    db_session.delete(target)
    db_session.flush()
    db_session.refresh(audit)
    assert audit.target_id is None
    event_id = event.id
    db_session.expire_all()
    assert telemetry.get_by_id(event_id) is None


def test_ground_truth_labels_are_isolated_from_schema_and_repos() -> None:
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES
    for table_name, table in Base.metadata.tables.items():
        lowered_table = table_name.lower()
        for token in FORBIDDEN_GROUND_TRUTH_TOKENS:
            assert token not in lowered_table
        for col in table.columns:
            lowered_col = col.name.lower()
            for token in FORBIDDEN_GROUND_TRUTH_TOKENS:
                assert token not in lowered_col, (
                    f"Ground-truth column '{col.name}' must not exist in live table '{table_name}'."
                )

    # Confirm ORM models and repositories expose no ground-truth accessors or mutation methods.
    for mod in (orm_models, repo_module):
        for attr_name in dir(mod):
            lowered = attr_name.lower()
            for token in FORBIDDEN_GROUND_TRUTH_TOKENS:
                assert token not in lowered

    for name in dir(repo_module):
        obj = getattr(repo_module, name)
        if isinstance(obj, type) and name.endswith("Repository"):
            for forbidden in FORBIDDEN_MUTATION_METHOD_NAMES:
                assert not hasattr(obj, forbidden), (
                    f"Repository '{name}' must not expose '{forbidden}'."
                )
