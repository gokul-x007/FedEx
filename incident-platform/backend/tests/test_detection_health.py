"""Health must represent detector progress, not merely a live process."""
from threading import Event
from uuid import uuid4
import os
import subprocess
import sys

from app.core.config import Settings
from app.detection import health
from app.detection.worker import DetectionWorker


def test_health_marker_validates_freshness_failure_and_disabled_state(tmp_path, monkeypatch):
    monkeypatch.setattr(health, "HEALTH_FILE", tmp_path / "health.json")
    settings = Settings(_env_file=None)
    assert not health.is_healthy(settings)
    health.write_health("healthy")
    assert health.is_healthy(settings)
    health.write_health("degraded", 1)
    assert not health.is_healthy(settings)
    health.write_health("disabled")
    assert not health.is_healthy(settings)
    assert health.is_healthy(Settings(_env_file=None, auto_detection_enabled=False))
    health.write_health("healthy")
    now = health.time.monotonic()
    monkeypatch.setattr(health.time, "monotonic", lambda: now + 10000)
    assert not health.is_healthy(settings)
    health.HEALTH_FILE.write_text("invalid", encoding="utf-8")
    assert not health.is_healthy(settings)


def test_worker_health_stays_degraded_until_failed_target_is_retried(tmp_path, monkeypatch):
    monkeypatch.setattr(health, "HEALTH_FILE", tmp_path / "health.json")
    settings = Settings(_env_file=None)
    worker = DetectionWorker(None, settings)  # type: ignore[arg-type]
    worker.report_health = True
    failed, other = uuid4(), uuid4()
    monkeypatch.setattr(worker, "next_targets", lambda: [failed, other])
    def process(target):
        if target == failed:
            raise RuntimeError("sensitive detail must not be in the marker")
        return True
    monkeypatch.setattr(worker, "process_target", process)
    assert worker.run_batch() == 1
    assert not health.is_healthy(settings)
    assert "sensitive" not in health.HEALTH_FILE.read_text(encoding="utf-8")
    # Successful unrelated work must not hide a failure waiting for retry.
    monkeypatch.setattr(worker, "next_targets", lambda: [other])
    assert worker.run_batch() == 1 and not health.is_healthy(settings)
    monkeypatch.setattr(worker, "next_targets", lambda: [failed])
    monkeypatch.setattr(worker, "process_target", lambda _: True)
    assert worker.run_batch() == 1 and health.is_healthy(settings)
    stop = Event(); stop.set()
    assert worker.run_batch(stop) == 0


def test_scan_failure_is_reported_and_clears_after_success(tmp_path, monkeypatch):
    monkeypatch.setattr(health, "HEALTH_FILE", tmp_path / "health.json")
    settings = Settings(_env_file=None)
    worker = DetectionWorker(None, settings)  # type: ignore[arg-type]
    worker.report_health = True
    monkeypatch.setattr(worker, "next_targets", lambda: (_ for _ in ()).throw(RuntimeError("failure")))
    assert worker.run_batch() == 0 and not health.is_healthy(settings)
    monkeypatch.setattr(worker, "next_targets", lambda: [])
    assert worker.run_batch() == 0 and health.is_healthy(settings)


def test_health_waits_for_initial_full_target_sweep(tmp_path, monkeypatch):
    monkeypatch.setattr(health, "HEALTH_FILE", tmp_path / "health.json")
    settings = Settings(_env_file=None)
    worker = DetectionWorker(None, settings)  # type: ignore[arg-type]
    worker.report_health = True
    target = uuid4()
    def first_page():
        worker.cursor = target
        return [target]
    monkeypatch.setattr(worker, "next_targets", first_page)
    monkeypatch.setattr(worker, "process_target", lambda _: True)
    assert worker.run_batch() == 1 and not health.is_healthy(settings)
    def end_of_sweep():
        worker.cursor = None
        return []
    monkeypatch.setattr(worker, "next_targets", end_of_sweep)
    assert worker.run_batch() == 0 and health.is_healthy(settings)


def test_health_command_fails_closed_without_progress_marker(tmp_path):
    env = {**os.environ, "TEMP": str(tmp_path), "TMP": str(tmp_path), "TMPDIR": str(tmp_path),
           "AUTO_DETECTION_ENABLED": "true"}
    result = subprocess.run([sys.executable, "-m", "app.detection.health"], env=env,
                            capture_output=True, text=True, timeout=20, check=False)
    assert result.returncode == 1
    assert "unavailable, stale, or degraded" in result.stdout
