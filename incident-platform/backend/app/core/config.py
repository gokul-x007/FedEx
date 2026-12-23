"""Environment-backed configuration for the platform backend.

Secrets are never logged or returned by public API responses.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    platform_name: str = Field(default="the platform")
    platform_env: Literal["development", "test", "staging", "production"] = "development"
    log_level: str = "INFO"
    auto_detection_enabled: bool = True
    auto_detection_interval_seconds: float = Field(default=30, ge=1, le=3600)
    auto_detection_batch_size: int = Field(default=25, ge=1, le=500)
    auto_detection_statement_timeout_seconds: int = Field(default=20, ge=1, le=120)

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    # Platform internal database URL.
    # Must never point to an investigated target system.
    database_url: SecretStr | None = None

    # Optional LLM explanation provider (core workflow runs without any LLM).
    llm_provider: Literal["none", "ollama", "azure_openai", "groq", "gemini"] = "none"
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = Field(default=None, max_length=150, pattern=r"^[A-Za-z0-9._-]*$")
    gemini_timeout_seconds: float = Field(default=5.0, gt=0, le=15)
    gemini_max_tokens: int = Field(default=512, ge=64, le=1024)
    llm_daily_request_budget: int = Field(default=10, ge=0, le=10000)
    llm_daily_token_budget: int = Field(default=40000, ge=0, le=10000000)
    groq_api_key: SecretStr | None = None
    groq_model: str | None = Field(default=None, max_length=150)
    groq_timeout_seconds: float = Field(default=5.0, gt=0, le=15)
    groq_max_tokens: int = Field(default=512, ge=64, le=1024)
    ollama_base_url: str | None = None
    ollama_model: str | None = None
    azure_openai_endpoint: str | None = None
    azure_openai_api_key: SecretStr | None = None
    azure_openai_deployment: str | None = None

    def public_summary(self) -> dict[str, object]:
        """Return a non-sensitive configuration summary safe for logging."""
        return {
            "platform_name": self.platform_name,
            "platform_env": self.platform_env,
            "log_level": self.log_level,
            "llm_provider": self.llm_provider,
            "database_url_configured": self.database_url is not None,
            "cors_origins_count": len(self.cors_origins),
        }


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
