"""Security guardrails tests: config hardening, rate limiting, CORS, headers."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.core.rate_limit import rate_limiter


def test_settings_forbids_postgres_superuser_role() -> None:
    with pytest.raises(ValueError, match="superuser"):
        Settings(
            DATABASE_URL="postgresql+psycopg://postgres:secret@127.0.0.1:5432/lina_db",
            JWT_SECRET_KEY="a" * 40,
        )


def test_settings_enforces_min_jwt_secret_length() -> None:
    with pytest.raises(ValueError, match="32"):
        Settings(
            DATABASE_URL="postgresql+psycopg://lina_app:secret@127.0.0.1:5432/lina_db",
            JWT_SECRET_KEY="too_short",
        )


def test_public_verify_rate_limit_enforced(
    client: TestClient, test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    tight = test_settings.model_copy(
        update={
            "RATE_LIMIT_ENABLED": True,
            "RATE_LIMIT_VERIFY_REQUESTS": 3,
            "RATE_LIMIT_VERIFY_WINDOW_SECONDS": 60,
        }
    )
    rate_limiter.reset()
    monkeypatch.setattr("app.core.rate_limit.get_settings", lambda: tight)

    payload = {"record_type": "domain", "value": "ratecheck.lina.com.br"}
    for _ in range(3):
        assert client.post("/api/v1/verify", json=payload).status_code == 200

    blocked = client.post("/api/v1/verify", json=payload)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    assert "retry-after" in blocked.headers


def test_cors_and_security_headers(client: TestClient) -> None:
    allowed = client.options(
        "/api/v1/verify",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    disallowed = client.options(
        "/api/v1/verify",
        headers={
            "Origin": "https://malicious.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert disallowed.headers.get("access-control-allow-origin") is None

    health = client.get("/health")
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("referrer-policy") == "no-referrer"
