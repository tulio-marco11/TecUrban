"""Tests for LINA Verify: record CRUD, normalization, revocation, expiry, and tamper detection."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import DigitalSignature, OfficialRecord, User


def test_create_and_verify_official_records_all_types(
    client: TestClient, operator_user: User, make_auth_headers
) -> None:
    headers = make_auth_headers(operator_user)
    cases = [
        (
            "domain",
            "Portal.Lina.com.br.",
            "portal.lina.com.br",
            "Domínio oficial do portal do investidor",
        ),
        (
            "link",
            "HTTPS://Portal.Lina.com.br:443/avisos?id=10#sec",
            "https://portal.lina.com.br/avisos?id=10",
            "Link oficial do comunicado trimestral",
        ),
        (
            "message_code",
            "  lina-2026-0001  ",
            "LINA-2026-0001",
            "Código de comunicado oficial via e-mail",
        ),
        (
            "wallet",
            "0x742d35Cc6634C0532925a3b844Bc454e4438f44e",
            "0x742d35cc6634c0532925a3b844bc454e4438f44e",
            "Carteira oficial de custódia institucional",
        ),
    ]

    for record_type, raw_val, expected_norm, desc in cases:
        create_resp = client.post(
            "/api/v1/records",
            headers=headers,
            json={
                "record_type": record_type,
                "value": raw_val,
                "description": desc,
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        created = create_resp.json()
        assert created["normalized_value"] == expected_norm
        assert created["status"] == "active"
        assert created["version"] == 1
        assert created["latest_signature"]["algorithm"] == "Ed25519"

        verify_resp = client.post(
            "/api/v1/verify",
            json={"record_type": record_type, "value": expected_norm},
        )
        assert verify_resp.status_code == 200
        vdata = verify_resp.json()
        assert vdata["status"] == "official"
        assert vdata["label"] == "Oficial"
        assert vdata["reason_code"] == "verified_official"
        assert vdata["signature"]["verified"] is True


def test_verify_unrecognized_returns_clear_non_fraud_disclaimer(
    client: TestClient,
) -> None:
    resp = client.post(
        "/api/v1/verify",
        json={"record_type": "domain", "value": "desconhecido.com.br"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "unrecognized"
    assert data["label"] == "Não reconhecido"
    assert data["reason_code"] == "not_found"
    assert "não significa automaticamente fraude" in data["disclaimer"].lower()
    assert data["record"] is None


def test_duplicate_active_record_returns_409(
    client: TestClient, operator_user: User, make_auth_headers
) -> None:
    headers = make_auth_headers(operator_user)
    payload = {
        "record_type": "domain",
        "value": "oficial.lina.com.br",
        "description": "Domínio principal oficial",
    }
    assert client.post("/api/v1/records", headers=headers, json=payload).status_code == 201
    dup = client.post(
        "/api/v1/records",
        headers=headers,
        json={**payload, "value": "OFICIAL.LINA.COM.BR."},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CONFLICT"


def test_revoke_record_updates_version_signature_and_verify_result(
    client: TestClient,
    operator_user: User,
    security_user: User,
    make_auth_headers,
) -> None:
    create_resp = client.post(
        "/api/v1/records",
        headers=make_auth_headers(operator_user),
        json={
            "record_type": "message_code",
            "value": "LINA-2026-REV1",
            "description": "Código temporário de campanha",
        },
    )
    record_id = create_resp.json()["id"]

    # Operator cannot revoke (only admin/security)
    forbidden = client.post(
        f"/api/v1/records/{record_id}/revoke",
        headers=make_auth_headers(operator_user),
        json={"reason": "Tentativa sem permissão"},
    )
    assert forbidden.status_code == 403

    # Security revokes successfully
    revoked = client.post(
        f"/api/v1/records/{record_id}/revoke",
        headers=make_auth_headers(security_user),
        json={"reason": "Campanha comprometida por phishing"},
    )
    assert revoked.status_code == 200
    rdata = revoked.json()
    assert rdata["status"] == "revoked"
    assert rdata["version"] == 2
    assert rdata["latest_signature"]["record_version"] == 2

    # Public verify now marks it as unrecognized with reason_code=revoked
    verify_resp = client.post(
        "/api/v1/verify",
        json={"record_type": "message_code", "value": "LINA-2026-REV1"},
    )
    assert verify_resp.status_code == 200
    vdata = verify_resp.json()
    assert vdata["status"] == "unrecognized"
    assert vdata["reason_code"] == "revoked"
    assert vdata["signature"]["verified"] is False

    # Re-registering the same normalized value after revocation is allowed
    reregister = client.post(
        "/api/v1/records",
        headers=make_auth_headers(operator_user),
        json={
            "record_type": "message_code",
            "value": "LINA-2026-REV1",
            "description": "Reemissão validada após contenção",
        },
    )
    assert reregister.status_code == 201


def test_expired_record_is_not_official(
    client: TestClient,
    operator_user: User,
    db_session: Session,
    make_auth_headers,
) -> None:
    future_exp = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    create_resp = client.post(
        "/api/v1/records",
        headers=make_auth_headers(operator_user),
        json={
            "record_type": "domain",
            "value": "temp.lina.com.br",
            "description": "Domínio promocional temporário",
            "expires_at": future_exp,
        },
    )
    assert create_resp.status_code == 201
    record_id = uuid.UUID(create_resp.json()["id"])

    # Simulate expiry in DB
    rec = db_session.execute(
        select(OfficialRecord).where(OfficialRecord.id == record_id)
    ).scalar_one()
    rec.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    verify_resp = client.post(
        "/api/v1/verify",
        json={"record_type": "domain", "value": "temp.lina.com.br"},
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["status"] == "unrecognized"
    assert verify_resp.json()["reason_code"] == "expired"


def test_direct_database_tampering_invalidates_verification(
    client: TestClient,
    operator_user: User,
    db_session: Session,
    make_auth_headers,
) -> None:
    create_resp = client.post(
        "/api/v1/records",
        headers=make_auth_headers(operator_user),
        json={
            "record_type": "wallet",
            "value": "0x1111111111111111111111111111111111111111",
            "description": "Carteira institucional",
        },
    )
    record_id = uuid.UUID(create_resp.json()["id"])

    # Attacker tampers directly with the stored signature in PostgreSQL
    sig = db_session.execute(
        select(DigitalSignature).where(DigitalSignature.record_id == record_id)
    ).scalar_one()
    sig.signature = "AAAA" + sig.signature[4:]
    db_session.commit()

    verify_resp = client.post(
        "/api/v1/verify",
        json={
            "record_type": "wallet",
            "value": "0x1111111111111111111111111111111111111111",
        },
    )
    assert verify_resp.status_code == 200
    data = verify_resp.json()
    assert data["status"] == "unrecognized"
    assert data["reason_code"] == "signature_invalid"
    assert data["signature"]["verified"] is False


def test_invalid_inputs_are_rejected(client: TestClient) -> None:
    invalid_cases = [
        {"record_type": "link", "value": "javascript:alert(1)"},
        {"record_type": "link", "value": "https://user:pass@evil.com/login"},
        {"record_type": "domain", "value": "https://not-a-bare-domain.com"},
        {"record_type": "wallet", "value": "0x12345_not_valid_wallet"},
        {"record_type": "message_code", "value": "a"},
    ]
    for payload in invalid_cases:
        resp = client.post("/api/v1/verify", json=payload)
        assert resp.status_code == 422, f"Expected 422 for {payload}, got {resp.status_code}"
