"""Application settings loaded safely from environment variables."""

from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """LINA cryptographic and verification service configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="LINA Verify API", alias="APP_NAME")
    environment: str = Field(default="development", alias="ENVIRONMENT")
    database_url: str = Field(
        default="sqlite:///./lina_dev.db",
        alias="DATABASE_URL",
    )
    signature_format_version: str = Field(
        default="lina-record-v1",
        alias="SIGNATURE_FORMAT_VERSION",
    )

    # Public verification keys (JSON mapping key_id -> PEM or raw base64 Ed25519 public key)
    trusted_public_keys_json: str = Field(
        default="{}",
        alias="LINA_TRUSTED_PUBLIC_KEYS_JSON",
    )

    # Signing key config — isolated from public verification and DB
    signing_key_id: str = Field(
        default="lina-dev-key-2026-01",
        alias="LINA_SIGNING_KEY_ID",
    )
    signing_private_key_pem: str = Field(
        default="",
        alias="LINA_SIGNING_PRIVATE_KEY_PEM",
        repr=False,
    )
    signing_private_key_path: str = Field(
        default="",
        alias="LINA_SIGNING_PRIVATE_KEY_PATH",
    )
    allow_ephemeral_dev_keys: bool = Field(
        default=False,
        alias="LINA_ALLOW_EPHEMERAL_DEV_KEYS",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
