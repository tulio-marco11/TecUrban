"""Application configuration via Pydantic Settings."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_ROOT / ".env"


class Settings(BaseSettings):
    """Centralized, validated settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "LINA API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "testing", "production"] = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+psycopg://lina_app:change_me@127.0.0.1:5432/lina_db",
        description="SQLAlchemy PostgreSQL URL using a dedicated least-privilege role.",
    )
    DB_POOL_SIZE: int = Field(default=5, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0, le=100)
    DB_ECHO: bool = False

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Authentication (JWT)
    JWT_SECRET_KEY: SecretStr = Field(
        default=SecretStr("dev-only-change-me-jwt-secret-key-min-32-chars"),
        description="HMAC secret used to sign JWT access tokens.",
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=5, le=1440)

    # Digital Signatures (Ed25519)
    SIGNING_PUBLIC_KEY_ID: str = "lina-ed25519-v1"
    SIGNING_PRIVATE_KEY_PEM: SecretStr | None = None
    SIGNING_PUBLIC_KEY_PEM: str | None = None
    SIGNING_PRIVATE_KEY_FILE: str | None = None
    SIGNING_PUBLIC_KEY_FILE: str | None = None
    TRUSTED_PUBLIC_KEYS_JSON: str | None = None

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_VERIFY_REQUESTS: int = Field(default=60, ge=1)
    RATE_LIMIT_VERIFY_WINDOW_SECONDS: int = Field(default=60, ge=1)
    RATE_LIMIT_AUTH_REQUESTS: int = Field(default=15, ge=1)
    RATE_LIMIT_AUTH_WINDOW_SECONDS: int = Field(default=60, ge=1)

    @field_validator("DATABASE_URL")
    @classmethod
    def forbid_postgres_superuser(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.username and parsed.username.lower() == "postgres":
            raise ValueError(
                "DATABASE_URL must not use the 'postgres' superuser role. "
                "Create and use a dedicated least-privilege role such as 'lina_app'."
            )
        return value

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def validate_jwt_secret_length(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters long.")
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        raw = self.CORS_ORIGINS.strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            return [str(origin).strip() for origin in parsed if str(origin).strip()]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def trusted_public_keys(self) -> dict[str, str]:
        if not self.TRUSTED_PUBLIC_KEYS_JSON:
            return {}
        parsed = json.loads(self.TRUSTED_PUBLIC_KEYS_JSON)
        if not isinstance(parsed, dict):
            raise ValueError("TRUSTED_PUBLIC_KEYS_JSON must be a JSON object.")
        return {str(k): str(v) for k, v in parsed.items()}


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
