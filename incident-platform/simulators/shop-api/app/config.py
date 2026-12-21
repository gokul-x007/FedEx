"""Configuration for the Target A Shop API simulator."""

from functools import lru_cache
from uuid import UUID

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class ShopSettings(BaseSettings):
    """Environment-backed settings for Target A Shop API."""

    model_config = SettingsConfigDict(
        env_prefix="SHOP_",
        extra="ignore",
        case_sensitive=False,
    )

    service_name: str = "shop-api"
    db_service_name: str = "shop-db"

    # Stable deterministic UUIDs for simulated Target A and its services.
    target_id: UUID = UUID("11111111-1111-4111-8111-111111111111")
    api_service_id: UUID = UUID("22222222-2222-4222-8222-222222222222")
    db_service_id: UUID = UUID("33333333-3333-4333-8333-333333333333")

    database_url: SecretStr = Field(
        default=SecretStr(
            "postgresql+psycopg://shop_user:shop_local_dev_only@localhost:5433/target_a_shop"
        )
    )
    pool_size: int = Field(default=3, ge=1, le=50)
    max_overflow: int = Field(default=2, ge=0, le=50)
    pool_timeout_seconds: float = Field(default=0.5, gt=0.05, le=30.0)
    db_connect_timeout_seconds: int = Field(default=2, ge=1, le=15)

    heartbeat_interval_seconds: float = 10.0
    max_telemetry_buffer: int = 500
    log_level: str = "INFO"


@lru_cache
def get_shop_settings() -> ShopSettings:
    """Return cached settings for Target A Shop API."""
    return ShopSettings()
