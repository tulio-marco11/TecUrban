"""Tests for /health, /docs, /openapi.json, and /api/v1/public-key."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError


def test_health_ok_with_real_postgres(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["service"] == "LINA API"
    assert "timestamp" in data


def test_health_degraded_hides_internal_db_error(
    client: TestClient, monkeypatch
) -> None:
    def _boom(_db):
        raise OperationalError("SELECT 1", {}, Exception("secret_db_password_leak"))

    monkeypatch.setattr("app.routes.health.check_database_connection", _boom)

    response = client.get("/health")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "degraded"
    assert data["database"] == "disconnected"
    assert "secret_db_password_leak" not in response.text


def test_swagger_and_openapi_available(client: TestClient) -> None:
    docs = client.get("/docs")
    assert docs.status_code == 200
    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    spec = openapi.json()
    assert "/health" in spec["paths"]
    assert "/api/v1/verify" in spec["paths"]


def test_public_key_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/public-key")
    assert response.status_code == 200
    data = response.json()
    assert data["algorithm"] == "Ed25519"
    assert data["public_key_id"] == "lina-test-ed25519-v1"
    assert "BEGIN PUBLIC KEY" in data["public_key_pem"]
    assert "PRIVATE KEY" not in data["public_key_pem"]
