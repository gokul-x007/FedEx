"""Isolated PostgreSQL connection-exhaustion controller for disposable Target A."""

from __future__ import annotations

import threading
from dataclasses import dataclass

import psycopg


@dataclass(slots=True)
class ExhaustionStatus:
    active: bool
    held_connections: int
    target_db_host: str


class ConnectionExhaustionController:
    """Opens and holds real PostgreSQL connections against Target A's disposable DB."""

    def __init__(self, database_url: str) -> None:
        # Normalize SQLAlchemy-style URL to libpq-compatible postgresql:// URL.
        self._dsn = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        self._lock = threading.Lock()
        self._connections: list[psycopg.Connection] = []

    def start(self, count: int = 18) -> dict[str, object]:
        """Hold `count` open connections to exhaust Target A's PostgreSQL connection slots."""
        if count < 1 or count > 100:
            raise ValueError("count must be between 1 and 100.")

        with self._lock:
            opened = 0
            last_error: str | None = None
            while len(self._connections) < count:
                try:
                    conn = psycopg.connect(self._dsn, connect_timeout=2, autocommit=True)
                    conn.execute("SELECT 1")
                    self._connections.append(conn)
                    opened += 1
                except psycopg.Error as exc:
                    last_error = type(exc).__name__
                    break
            return {
                "active": len(self._connections) > 0,
                "newly_opened": opened,
                "held_connections": len(self._connections),
                "saturation_error": last_error,
            }

    def stop(self) -> dict[str, object]:
        """Close all held connections so Target A recovers cleanly."""
        with self._lock:
            closed = 0
            for conn in self._connections:
                try:
                    conn.close()
                    closed += 1
                except psycopg.Error:
                    pass
            self._connections.clear()
            return {
                "active": False,
                "closed_connections": closed,
                "held_connections": 0,
            }

    def status(self) -> dict[str, object]:
        with self._lock:
            return {
                "active": len(self._connections) > 0,
                "held_connections": len(self._connections),
            }
