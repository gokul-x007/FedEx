"""Automatic detection against the existing isolated Phase 4A test database."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event

from sqlalchemy import func, select

from app.core.config import Settings
from app.db.models import Evidence, Incident
from app.detection.worker import DetectionWorker
from tests.test_incident_detection import client, engine, _event, _seed


def _worker(factory, target, monkeypatch):
    worker = DetectionWorker(factory, Settings(_env_file=None, auto_detection_interval_seconds=1))
    monkeypatch.setattr(worker, "next_targets", lambda: [target])
    return worker


def _ingest(api, *events):
    response = api.post("/api/v1/telemetry/events", json={"events": [e.model_dump(mode="json", exclude_none=True) for e in events]})
    assert response.status_code == 201, response.text


def test_automatic_detection_recovery_and_internal_workflow(client, monkeypatch):
    api, factory = client
    target, service = _seed(factory)
    now = datetime.now(UTC).replace(microsecond=0)
    healthy = _event(target, service, "service_health", now, health_status="healthy")
    unhealthy = _event(target, service, "service_health", now + timedelta(seconds=1), health_status="unhealthy")
    _ingest(api, healthy, unhealthy)
    # The automatic path must never call an LLM; the later investigation is explicit.
    monkeypatch.setattr("app.investigation.engine._provider_advisory", lambda *args: (_ for _ in ()).throw(AssertionError("provider invoked")))
    worker = _worker(factory, target, monkeypatch)
    assert worker.run_batch() == 1
    with factory() as session:
        incident = session.scalars(select(Incident).where(Incident.target_id == target)).one()
        incident_id = incident.id
        assert incident.status == "open" and incident.severity == "critical"
        assert session.scalar(select(func.count(Evidence.id)).where(Evidence.incident_id == incident_id)) == 2
    assert worker.run_batch() == 0
    manual = api.post("/api/v1/incidents/detect", json={"target_id": str(target)})
    assert manual.status_code == 200 and manual.json()["created_incident_ids"] == []
    recovery = _event(target, service, "service_health", now + timedelta(seconds=2), health_status="healthy")
    _ingest(api, recovery)
    assert worker.run_batch() == 1
    with factory() as session:
        incidents = session.scalars(select(Incident).where(Incident.target_id == target)).all()
        assert len(incidents) == 1 and incidents[0].status == "closed"
        assert session.scalar(select(func.count(Evidence.id)).where(Evidence.incident_id == incident_id)) == 2
    monkeypatch.setattr("app.investigation.engine._provider_advisory", lambda *args: (None, "provider_disabled"))
    investigation = api.post(f"/api/v1/incidents/{incident_id}/investigation")
    assert investigation.status_code == 200 and investigation.json()["provider_status"] == "deterministic_fallback"
    report = api.post(f"/api/v1/incidents/{incident_id}/reports")
    assert report.status_code == 200 and report.json()["remediation_executed"] is False
    body = report.json(); recommendation = body["recommendations"][0]
    decision = api.post(f"/api/v1/incidents/{incident_id}/reports/{body['id']}/recommendations/{recommendation['id']}/decisions",
                        json={"decision": "approved", "reviewer": "test operator", "reason": "isolated verification"})
    assert decision.status_code == 200 and decision.json()["remediation_executed"] is False
    assert decision.json()["reviewer_identity_verified"] is False


def test_failed_target_rolls_back_and_retries_without_blocking_other_targets(client, monkeypatch):
    api, factory = client
    first, service1 = _seed(factory); second, service2 = _seed(factory)
    now = datetime.now(UTC)
    for target, service in ((first, service1), (second, service2)):
        _ingest(api, _event(target, service, "service_health", now, health_status="healthy"),
                _event(target, service, "service_health", now + timedelta(seconds=1), health_status="degraded"))
    worker = _worker(factory, first, monkeypatch)
    monkeypatch.setattr(worker, "next_targets", lambda: [first, second])
    from app.detection import worker as module
    original = module.detect_for_target
    def fail_first(session, target):
        result = original(session, target)
        if target == first:
            raise RuntimeError("injected failure")
        return result
    monkeypatch.setattr(module, "detect_for_target", fail_first)
    assert worker.run_batch() == 1
    with factory() as session:
        assert session.scalar(select(func.count(Incident.id)).where(Incident.target_id == first)) == 0
        assert session.scalar(select(func.count(Incident.id)).where(Incident.target_id == second)) == 1
    monkeypatch.setattr(module, "detect_for_target", original)
    assert worker.run_batch() == 1
    with factory() as session:
        assert session.scalar(select(func.count(Incident.id)).where(Incident.target_id == first)) == 1


def test_manual_and_automatic_detection_share_target_lock(client, monkeypatch):
    api, factory = client
    target, service = _seed(factory); now = datetime.now(UTC)
    _ingest(api, _event(target, service, "service_health", now, health_status="healthy"),
            _event(target, service, "service_health", now + timedelta(seconds=1), health_status="degraded"))
    worker = _worker(factory, target, monkeypatch)
    with ThreadPoolExecutor(max_workers=2) as pool:
        auto = pool.submit(worker.run_batch)
        manual = pool.submit(api.post, "/api/v1/incidents/detect", json={"target_id": str(target)})
        assert auto.result() == 1 and manual.result().status_code == 200
    with factory() as session:
        incident = session.scalars(select(Incident).where(Incident.target_id == target)).one()
        assert session.scalar(select(func.count(Evidence.id)).where(Evidence.incident_id == incident.id)) == 2


def test_stop_signal_prevents_starting_additional_work(client, monkeypatch):
    _, factory = client
    worker = _worker(factory, _seed(factory)[0], monkeypatch)
    stop = Event(); stop.set()
    monkeypatch.setattr(worker, "process_target", lambda _: (_ for _ in ()).throw(AssertionError("work after stop")))
    assert worker.run_batch(stop) == 0


def test_scheduler_runs_automatically_and_respects_shutdown(client, monkeypatch, tmp_path):
    api, factory = client
    target, service = _seed(factory); now = datetime.now(UTC)
    _ingest(api, _event(target, service, "service_health", now, health_status="healthy"),
            _event(target, service, "service_health", now + timedelta(seconds=1), health_status="degraded"))
    from app.detection import worker as module
    from app.detection import health
    health_file = tmp_path / "worker-health.json"
    monkeypatch.setattr(module, "HEALTH_FILE", health_file)
    monkeypatch.setattr(health, "HEALTH_FILE", health_file)
    class OneCycle(Event):
        def wait(self, timeout=None):
            self.set()
            return True
    monkeypatch.setattr(module, "Event", OneCycle)
    monkeypatch.setattr(module.signal, "signal", lambda *_: None)
    monkeypatch.setattr(module, "get_settings", lambda: Settings(_env_file=None, auto_detection_interval_seconds=1))
    monkeypatch.setattr(module, "get_session_factory", lambda _: factory)
    monkeypatch.setattr(module, "dispose_engine", lambda: None)
    monkeypatch.setattr(module.DetectionWorker, "next_targets", lambda _: [target])
    module.run()
    with factory() as session:
        assert session.scalar(select(func.count(Incident.id)).where(Incident.target_id == target)) == 1


def test_target_scanning_is_bounded_and_advances_cursor(client):
    _, factory = client
    worker = DetectionWorker(factory, Settings(_env_file=None, auto_detection_batch_size=1))
    first = worker.next_targets()
    second = worker.next_targets()
    assert len(first) == len(second) == 1 and first[0] < second[0]


def test_unchanged_or_irrelevant_telemetry_does_not_trigger_detection(client, monkeypatch):
    api, factory = client
    target, service = _seed(factory); now = datetime.now(UTC)
    worker = _worker(factory, target, monkeypatch)
    _ingest(api, _event(target, service, "heartbeat", now, alive=True))
    assert worker.run_batch() == 0
    _ingest(api, _event(target, service, "service_health", now, health_status="healthy"))
    assert worker.run_batch() == 1
    _ingest(api, _event(target, service, "heartbeat", now + timedelta(seconds=1), alive=True))
    assert worker.run_batch() == 0


def test_restart_rescans_without_duplicate_incidents_or_evidence(client, monkeypatch):
    api, factory = client
    target, service = _seed(factory); now = datetime.now(UTC)
    _ingest(api, _event(target, service, "service_health", now, health_status="healthy"),
            _event(target, service, "service_health", now + timedelta(seconds=1), health_status="degraded"))
    assert _worker(factory, target, monkeypatch).run_batch() == 1
    assert _worker(factory, target, monkeypatch).run_batch() == 1  # fresh process cache
    with factory() as session:
        incident = session.scalars(select(Incident).where(Incident.target_id == target)).one()
        assert session.scalar(select(func.count(Evidence.id)).where(Evidence.incident_id == incident.id)) == 2
