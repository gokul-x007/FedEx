"""Phase 4C reports and decisions use only the isolated integration database."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select
from app.db.models import AuditEvent
from tests.test_incident_detection import client, engine, _event, _seed, _store
from tests.test_investigation import _incident


def _setup(api, factory, *, diagnosed=False):
    target, service = _seed(factory)
    now = datetime(2026, 12, 21, tzinfo=UTC)
    incident = _incident(factory, target, service, now, _event(target, service, "service_health", now, health_status="unhealthy"))
    if diagnosed:
        _store(factory, _event(target, service, "log", now + timedelta(seconds=1), message="too many connections", level="ERROR"),
               _event(target, service, "metric", now + timedelta(seconds=2), name="pg_connections_active", value=98, payload={"pool_max": 100}))
    response = api.post(f"/api/v1/incidents/{incident}/investigation")
    assert response.status_code == 200
    return incident, response.json()


def test_diagnosed_report_is_bound_to_snapshot_and_idempotent(client, monkeypatch):
    api, factory = client
    incident, investigation = _setup(api, factory, diagnosed=True)
    monkeypatch.setattr("app.investigation.engine._provider_advisory", lambda *args: (_ for _ in ()).throw(AssertionError("provider called")))
    path = f"/api/v1/incidents/{incident}/reports"
    response = api.post(path)
    assert response.status_code == 200
    report = response.json()
    assert report["investigation_snapshot_id"] == investigation["run_id"]
    assert report["diagnosis_status"] == "diagnosed" and report["root_cause"] == investigation["root_cause"]
    assert report["recommendations"][0]["context"] == "retrospective"
    assert report["recommendations"][0]["supporting_evidence_ids"] == investigation["supporting_evidence_ids"]
    assert report["recommendations"][0]["execution_status"] == "not_executed"
    assert report["recommendations"][0]["approval_status"] == "pending_review"
    assert api.post(path).json()["id"] == report["id"]
    assert api.get(path + "/latest").json()["id"] == report["id"]
    assert len(api.get(path).json()) == 1


def test_concurrent_conflicting_decisions_cannot_both_win(client):
    from concurrent.futures import ThreadPoolExecutor
    api, factory = client
    incident, _ = _setup(api, factory, diagnosed=True)
    report = api.post(f"/api/v1/incidents/{incident}/reports").json()
    rec = report["recommendations"][0]
    path = f"/api/v1/incidents/{incident}/reports/{report['id']}/recommendations/{rec['id']}/decisions"
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda decision: api.post(path, json={"decision": decision, "reviewer": "operator"}), ["approved", "rejected"]))
    assert sorted(response.status_code for response in responses) == [200, 409]


def test_inconclusive_recommendation_and_missing_resources(client):
    api, factory = client
    target, service = _seed(factory)
    now = datetime(2026, 12, 21, tzinfo=UTC)
    incident = _incident(factory, target, service, now, _event(target, service, "log", now, message="ordinary event", level="INFO"))
    path = f"/api/v1/incidents/{incident}/reports"
    assert api.post(path).status_code == 409
    assert api.get(path + "/latest").status_code == 404
    assert api.post(f"/api/v1/incidents/{incident}/investigation").status_code == 200
    report = api.post(path).json()
    rec = report["recommendations"][0]
    assert report["diagnosis_status"] == "inconclusive" and report["root_cause"] is None
    assert rec["title"] == "Collect and review additional evidence" and rec["related_hypothesis_id"] is None
    assert rec["supporting_evidence_ids"] == [] and report["remediation_executed"] is False
    assert api.get(f"/api/v1/incidents/{uuid4()}/reports").status_code == 404
    assert api.post("/api/v1/incidents/invalid/reports").status_code == 422


@pytest.mark.parametrize("decision", ["approved", "rejected"])
def test_decision_is_record_only_idempotent_and_conflicts_rejected(client, decision):
    api, factory = client
    incident, _ = _setup(api, factory, diagnosed=True)
    report = api.post(f"/api/v1/incidents/{incident}/reports").json()
    rec = report["recommendations"][0]
    url = f"/api/v1/incidents/{incident}/reports/{report['id']}/recommendations/{rec['id']}/decisions"
    payload = {"decision": decision, "reviewer": "operator", "reason": "reviewed"}
    response = api.post(url, json=payload)
    assert response.status_code == 200 and response.json()["remediation_executed"] is False
    assert response.json()["reviewer_identity_verified"] is False
    assert api.post(url, json=payload).json()["decision_id"] == response.json()["decision_id"]
    assert api.post(url, json={**payload, "decision": "rejected" if decision == "approved" else "approved"}).status_code == 409
    assert api.post(url, json={**payload, "reviewer": "other"}).status_code == 409
    assert api.post(url, json={**payload, "decision": "pending"}).status_code == 422
    assert api.post(url, json={**payload, "reviewer": " "}).status_code == 422
    assert api.get(f"/api/v1/incidents/{incident}/reports/{report['id']}/recommendations").json()[0]["approval_status"] == decision
    assert api.get(f"/api/v1/incidents/{uuid4()}/reports/{report['id']}").status_code == 404
    assert api.post(url.replace(rec["id"], str(uuid4())), json=payload).status_code == 404


def test_snapshot_reference_validation_rejects_unowned_evidence(client):
    api, factory = client
    incident, _ = _setup(api, factory, diagnosed=True)
    with factory() as session:
        audit = session.scalars(select(AuditEvent).where(AuditEvent.incident_id == incident, AuditEvent.operation == "phase4b_investigation")).one()
        details = dict(audit.details)
        hypotheses = [dict(item) for item in details["hypotheses"]]
        hypotheses[0]["supporting_evidence_ids"] = [str(uuid4())]
        details["hypotheses"] = hypotheses
        audit.details = details
        session.commit()
    assert api.post(f"/api/v1/incidents/{incident}/reports").status_code == 422


def test_new_snapshot_gets_new_report_and_does_not_inherit_approval(client):
    from app.db.models import Evidence, TelemetryEventRecord
    api, factory = client
    incident, investigation = _setup(api, factory, diagnosed=True)
    first = api.post(f"/api/v1/incidents/{incident}/reports").json()
    rec = first["recommendations"][0]
    url = f"/api/v1/incidents/{incident}/reports/{first['id']}/recommendations/{rec['id']}/decisions"
    assert api.post(url, json={"decision": "approved", "reviewer": "reviewer"}).status_code == 200
    with factory() as session:
        telemetry = session.scalars(select(TelemetryEventRecord).join(Evidence, Evidence.telemetry_event_id == TelemetryEventRecord.id)
                                    .where(Evidence.incident_id == incident).limit(1)).first()
        target, service, observed = telemetry.target_id, telemetry.service_id, telemetry.occurred_at
    _store(factory, _event(target, service, "log", observed + timedelta(seconds=8), message="too many connections", level="ERROR"))
    second_investigation = api.post(f"/api/v1/incidents/{incident}/investigation?refresh=true").json()
    assert second_investigation["run_id"] != investigation["run_id"]
    second = api.post(f"/api/v1/incidents/{incident}/reports").json()
    assert second["id"] != first["id"] and second["version"] == first["version"] + 1
    assert second["investigation_snapshot_id"] == second_investigation["run_id"]
    assert second["recommendations"][0]["approval_status"] == "pending_review"
    assert api.get(f"/api/v1/incidents/{incident}/reports/{first['id']}").json()["recommendations"][0]["approval_status"] == "approved"
    assert len(api.get(f"/api/v1/incidents/{incident}/reports").json()) == 2


def test_provider_limitation_tracks_actual_result(client, monkeypatch):
    api, factory = client
    target, service = _seed(factory)
    now = datetime(2026, 12, 21, tzinfo=UTC)
    incident = _incident(factory, target, service, now, _event(target, service, "service_health", now, health_status="unhealthy"))
    monkeypatch.setattr("app.investigation.engine._provider_advisory", lambda *args: ({"hypotheses": [], "diagnosis_explanation": "Advisory"}, "validated_advisory"))
    result = api.post(f"/api/v1/incidents/{incident}/investigation").json()
    assert result["provider_status"] == "validated_advisory"
    assert not any("provider unavailable or unconfigured" in item for item in result["limitations"])
    monkeypatch.setattr("app.investigation.engine._provider_advisory", lambda *args: (None, "provider_disabled"))
    _, fallback = _setup(api, factory)
    assert any("provider unavailable or unconfigured" in item for item in fallback["limitations"])
