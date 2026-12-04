"""Tests for Argon2id authentication, JWT validation, and RBAC user management."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import AuditLog, User


def test_password_stored_as_argon2id_never_plaintext(admin_user: User) -> None:
    assert admin_user.password_hash.startswith("$argon2id$")
    assert "AdminPassword123!" not in admin_user.password_hash


def test_login_success_and_me_endpoint(client: TestClient, admin_user: User) -> None:
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "ADMIN@lina.com.br", "password": "AdminPassword123!"},
    )
    assert login_resp.status_code == 200
    data = login_resp.json()
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0
    assert data["user"]["email"] == "admin@lina.com.br"
    assert "password_hash" not in data["user"]

    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["id"] == str(admin_user.id)


def test_login_invalid_password_returns_401_and_audits(
    client: TestClient, admin_user: User, db_session: Session
) -> None:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": admin_user.email, "password": "WrongPassword123!"},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"

    log = (
        db_session.execute(
            select(AuditLog).where(AuditLog.action == "LOGIN_FAILED")
        )
        .scalars()
        .first()
    )
    assert log is not None


def test_me_requires_valid_bearer_token(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}
        ).status_code
        == 401
    )


def test_admin_can_create_list_and_update_users(
    client: TestClient, admin_user: User, make_auth_headers
) -> None:
    headers = make_auth_headers(admin_user)
    create_resp = client.post(
        "/api/v1/auth/users",
        headers=headers,
        json={
            "name": "Novo Operador",
            "email": "novo.op@lina.com.br",
            "password": "StrongPassword99!",
            "role": "operator",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["role"] == "operator"

    list_resp = client.get("/api/v1/auth/users", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 2

    update_resp = client.patch(
        f"/api/v1/auth/users/{created['id']}",
        headers=headers,
        json={"role": "security", "is_active": False},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["role"] == "security"
    assert update_resp.json()["is_active"] is False

    # Inactive user cannot authenticate
    inactive_login = client.post(
        "/api/v1/auth/login",
        json={"email": "novo.op@lina.com.br", "password": "StrongPassword99!"},
    )
    assert inactive_login.status_code == 401


def test_non_admin_cannot_manage_users(
    client: TestClient, operator_user: User, viewer_user: User, make_auth_headers
) -> None:
    for user in (operator_user, viewer_user):
        headers = make_auth_headers(user)
        resp = client.post(
            "/api/v1/auth/users",
            headers=headers,
            json={
                "name": "Bloqueado",
                "email": "blocked@lina.com.br",
                "password": "StrongPassword99!",
                "role": "viewer",
            },
        )
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "FORBIDDEN"


def test_admin_cannot_deactivate_self(
    client: TestClient, admin_user: User, make_auth_headers
) -> None:
    resp = client.patch(
        f"/api/v1/auth/users/{admin_user.id}",
        headers=make_auth_headers(admin_user),
        json={"is_active": False},
    )
    assert resp.status_code == 403


def test_weak_password_rejected(
    client: TestClient, admin_user: User, make_auth_headers
) -> None:
    resp = client.post(
        "/api/v1/auth/users",
        headers=make_auth_headers(admin_user),
        json={
            "name": "Fraca",
            "email": "weak@lina.com.br",
            "password": "alllowercasepassword",
            "role": "viewer",
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
