"""Local, non-sensitive detection-worker progress probe for container health."""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

from app.core.config import Settings, get_settings

HEALTH_FILE = Path(tempfile.gettempdir()) / "nexora-detection-worker-health.json"


def write_health(state: str, failed_targets: int = 0) -> None:
    """Publish an atomic local progress marker without telemetry or credentials."""
    tmp: str | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=HEALTH_FILE.parent,
                                         prefix="nexora-detection-", delete=False) as handle:
            tmp = handle.name
            json.dump({"state": state, "failed_targets": failed_targets,
                       "updated_monotonic": time.monotonic()}, handle)
        os.replace(tmp, HEALTH_FILE)
        tmp = None
    finally:
        if tmp is not None:
            Path(tmp).unlink(missing_ok=True)


def is_healthy(settings: Settings) -> bool:
    try:
        data = json.loads(HEALTH_FILE.read_text(encoding="utf-8"))
        state = data["state"]
        if state == "disabled":
            return not settings.auto_detection_enabled
        age = time.monotonic() - float(data["updated_monotonic"])
        # Progress is published after each target. Allow for one bounded DB
        # operation and the configured pause, with a conservative margin.
        max_age = max(90.0, settings.auto_detection_interval_seconds * 2 +
                      settings.auto_detection_statement_timeout_seconds * 2 + 10)
        return (state == "healthy" and data["failed_targets"] == 0 and 0 <= age <= max_age)
    except (OSError, KeyError, ValueError, TypeError, json.JSONDecodeError):
        return False


if __name__ == "__main__":
    settings = get_settings()
    healthy = is_healthy(settings)
    if healthy:
        print("Detection worker disabled by configuration." if not settings.auto_detection_enabled
              else "Detection worker progress is healthy.")
    else:
        print("Detection worker progress is unavailable, stale, or degraded.")
    raise SystemExit(0 if healthy else 1)
