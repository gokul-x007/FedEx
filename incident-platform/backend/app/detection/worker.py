"""Bounded automatic detection over the internal telemetry database only.

One process polls registered targets fairly. Each target has an isolated
transaction and shares the detector's PostgreSQL advisory lock with manual
requests and other workers. No target network or provider is contacted.
"""
from __future__ import annotations

import logging
import signal
from collections import OrderedDict
from datetime import datetime
from threading import Event
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.db.models import Target, TelemetryEventRecord
from app.db.session import dispose_engine, get_session_factory
from app.detection.engine import detect_for_target

logger = logging.getLogger("platform.detection.worker")
RELEVANT_TYPES = ("metric", "log", "service_health")
CACHE_LIMIT = 1024


class DetectionWorker:
    def __init__(self, factory: sessionmaker[Session], settings: Settings) -> None:
        self.factory = factory
        self.settings = settings
        self.cursor: UUID | None = None
        self.signatures: OrderedDict[UUID, tuple[int, datetime | None]] = OrderedDict()

    def _timeout(self, session: Session) -> None:
        ms = self.settings.auto_detection_statement_timeout_seconds * 1000
        session.execute(text("SELECT set_config('statement_timeout', :value, true)"), {"value": str(ms)})
        session.execute(text("SELECT set_config('lock_timeout', :value, true)"), {"value": str(ms)})

    def next_targets(self) -> list[UUID]:
        with self.factory() as session:
            self._timeout(session)
            stmt = select(Target.id).order_by(Target.id).limit(self.settings.auto_detection_batch_size)
            if self.cursor is not None:
                stmt = stmt.where(Target.id > self.cursor)
            ids = list(session.scalars(stmt).all())
        self.cursor = ids[-1] if len(ids) == self.settings.auto_detection_batch_size else None
        return ids

    def process_target(self, target_id: UUID) -> bool:
        """Process a changed target, committing only after the detector succeeds."""
        with self.factory() as session:
            self._timeout(session)
            count, latest = session.execute(select(
                func.count(TelemetryEventRecord.id), func.max(TelemetryEventRecord.created_at)
            ).where(TelemetryEventRecord.target_id == target_id,
                    TelemetryEventRecord.event_type.in_(RELEVANT_TYPES))).one()
            signature = (count, latest)
            if not count or self.signatures.get(target_id) == signature:
                return False
            result = detect_for_target(session, target_id)
            session.commit()
        # Remember the pre-detection signature: concurrent inserts then trigger
        # another pass, including inserts that commit out of timestamp order.
        self.signatures[target_id] = signature
        self.signatures.move_to_end(target_id)
        if len(self.signatures) > CACHE_LIMIT:
            self.signatures.popitem(last=False)
        logger.info("automatic detection target=%s created=%s evidence_added=%s", target_id,
                    len(result["created_incident_ids"]), result["evidence_added"])
        return True

    def run_batch(self, stop: Event | None = None) -> int:
        """Process at most the configured number of targets; isolate failures."""
        if stop is not None and stop.is_set():
            return 0
        try:
            ids = self.next_targets()
        except Exception as exc:
            logger.warning("Automatic detection target scan failed (%s).", type(exc).__name__)
            return 0
        processed = 0
        for target_id in ids:
            if stop is not None and stop.is_set():
                # Resume after the last processed target, not the end of the page.
                self.cursor = None
                break
            try:
                processed += int(self.process_target(target_id))
            except Exception as exc:
                logger.warning("Automatic detection failed target=%s (%s); will retry on next scan.",
                               target_id, type(exc).__name__)
        return processed


def run() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level.upper())
    stop = Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    if not settings.auto_detection_enabled:
        logger.info("Automatic detection is disabled.")
        stop.wait()
        return
    try:
        worker = DetectionWorker(get_session_factory(settings), settings)
        while not stop.is_set():
            worker.run_batch(stop)
            stop.wait(settings.auto_detection_interval_seconds)
    finally:
        dispose_engine()


if __name__ == "__main__":
    run()
