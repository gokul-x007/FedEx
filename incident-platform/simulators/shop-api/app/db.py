"""Target A PostgreSQL connection pool and read-only shop queries."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError, TimeoutError as SATimeoutError

from app.config import ShopSettings


@dataclass(slots=True)
class PoolSnapshot:
    pool_size: int
    checked_out: int
    overflow: int
    pg_active_connections: int | None
    pg_max_connections: int | None


class ShopDatabase:
    """Manages Target A's PostgreSQL pool and read-only shop queries."""

    def __init__(self, settings: ShopSettings) -> None:
        self._settings = settings
        self._engine: Engine = create_engine(
            settings.database_url.get_secret_value(),
            pool_size=settings.pool_size,
            max_overflow=settings.max_overflow,
            pool_timeout=settings.pool_timeout_seconds,
            pool_pre_ping=True,
            future=True,
            connect_args={"connect_timeout": settings.db_connect_timeout_seconds},
        )

    @property
    def engine(self) -> Engine:
        return self._engine

    def dispose(self) -> None:
        self._engine.dispose()

    def check_health(self) -> tuple[bool, str | None]:
        """Run a lightweight SELECT 1 against Target A's PostgreSQL."""
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True, None
        except (SATimeoutError, SQLAlchemyError, OSError) as exc:
            return False, type(exc).__name__

    def list_products(self) -> list[dict[str, Any]]:
        with self._engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT id, sku, name, price_cents, stock_qty "
                    "FROM products ORDER BY id ASC"
                )
            ).mappings()
            return [dict(row) for row in rows]

    def list_orders(self) -> list[dict[str, Any]]:
        with self._engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT o.id, o.product_id, p.sku, o.quantity, o.status, o.created_at "
                    "FROM orders o JOIN products p ON p.id = o.product_id "
                    "ORDER BY o.id ASC"
                )
            ).mappings()
            result: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                item["created_at"] = item["created_at"].isoformat()
                result.append(item)
            return result

    def get_pool_snapshot(self) -> PoolSnapshot:
        """Inspect local SQLAlchemy pool counters and PostgreSQL connection usage."""
        pool = self._engine.pool
        checked_out = int(pool.checkedout())
        overflow = max(0, int(pool.overflow()))
        pg_active: int | None = None
        pg_max: int | None = None
        try:
            with self._engine.connect() as conn:
                pg_active = conn.execute(
                    text(
                        "SELECT COUNT(*) FROM pg_stat_activity "
                        "WHERE datname = current_database()"
                    )
                ).scalar_one()
                pg_max_raw = conn.execute(text("SHOW max_connections")).scalar_one()
                pg_max = int(pg_max_raw)
        except (SATimeoutError, SQLAlchemyError, OSError):
            pass

        return PoolSnapshot(
            pool_size=self._settings.pool_size,
            checked_out=checked_out,
            overflow=overflow,
            pg_active_connections=int(pg_active) if pg_active is not None else None,
            pg_max_connections=pg_max,
        )
