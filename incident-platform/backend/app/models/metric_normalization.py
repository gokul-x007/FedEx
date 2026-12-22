"""Validated interpretation of known connection capacity measurements."""
from dataclasses import dataclass
from math import isfinite
from typing import Any


@dataclass(frozen=True)
class ConnectionCapacity:
    scope: str
    value: float
    limit: float


def connection_capacity(name: str, value: float | None, unit: str | None, payload: dict[str, Any]) -> ConnectionCapacity | None:
    mapping = {"pg_active_connections": ("database", "max_connections"),
               "pg_connections_active": ("application_pool", "pool_max")}
    if name not in mapping or unit not in (None, "connections"):
        return None
    scope, key = mapping[name]
    limit = payload.get(key)
    if (isinstance(value, bool) or not isinstance(value, (float, int)) or not isfinite(value) or value < 0
        or isinstance(limit, bool) or not isinstance(limit, (float, int)) or not isfinite(limit) or limit <= 0):
        return None
    return ConnectionCapacity(scope, float(value), float(limit))
