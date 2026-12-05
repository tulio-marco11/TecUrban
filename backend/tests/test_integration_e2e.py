"""Full end-to-end integration tests across Auth, RBAC, LINA Verify, Crypto Tampering,
Incident Containment, Audit Trail, and Standardized Error Envelopes."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import OfficialRecord, User


def test_full_end_to_end_lifecycle_and_tamper_resistance(
    client: TestClient,
    admin_user: User,
    db_session: Session,
) -> None:
    # 1. Admin logs in via HTTP endpoint
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": admin_user.email, "password": "AdminPassword123!"},
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    # 2. Admin creates an operator and a security analyst
    op_resp = client.post(
        "/api/v1/auth/users",
        headers=admin_headers,
        json={
            "name": "Operadora Integracao",
            "email": "op.e2e@lina.com.br",
            "password": "OpE2ePassword123!",
            "role": "operator",
        },
    )
    assert op_resp.status_code == 201

    sec_resp = client.post(
        "/api/v1/auth/users",
        headers=admin_headers,
        json={
            "name": "Analista Seguranca E2E",
            "email": "sec.e2e@lina.com.br",
            "password": "SecE2ePassword123!",
            "role": "security",
        },
    )
    assert sec_resp.status_code == 201

    # 3. Operator logs in and registers two signed official records
    op_login = client.post(
        "/api/v1/auth/login",
        json={"email": "op.e2e@lina.com.br", "password": "OpE2ePassword123!"},
    )
    op_headers = {"Authorization": f"Bearer {op_login.json()['access_token']}"}

    rec_domain = client.post(
        "/api/v1/records",
        headers=op_headers,
        json={
            "record_type": "domain",
            "value": "ri.atlas-invest.com.br",
            "description": "Portal oficial de RI Atlas",
        },
    )
    assert rec_domain.status_code == 201
    domain_id = rec_domain.json()["id"]

    rec_link = client.post(
        "/api/v1/records",
        headers=op_headers,
        json={
            "record_type": "link",
            "value": "https://ri.atlas-invest.com.br/comunicados/2026",
            "description": "Link oficial do fato relevante 2026",
        },
    )
    assert rec_link.status_code == 201
    link_id = rec_link.json()["id"]

    # 4. Public LINA Verify confirms both records as Oficial with valid Ed25519 signature
    v_domain = client.post(
        "/api/v1/verify",
        json={"record_type": "domain", "value": "RI.ATLAS-INVEST.COM.BR."},
    )
    assert v_domain.status_code == 200
    assert v_domain.json()["status"] == "official"
    assert v_domain.json()["signature"]["verified"] is True

    # 5. Tampering ONLY the description directly in PostgreSQL MUST invalidate lina-record-v1!
    db_rec = db_session.execute(
        select(OfficialRecord).where(OfficialRecord.id == uuid.UUID(domain_id))
    ).scalar_one()
    db_rec.description = "Descrição adulterada por invasor no banco"
    db_session.commit()

    v_tampered = client.post(
        "/api/v1/verify",
        json={"record_type": "domain", "value": "ri.atlas-invest.com.br"},
    )
    assert v_tampered.status_code == 200
    assert v_tampered.json()["status"] == "unrecognized"
    assert v_tampered.json()["reason_code"] == "signature_invalid"
    assert v_tampered.json()["signature"]["verified"] is False

    # 6. Security logs in and contains a critical incident by immediately revoking the link
    sec_login = client.post(
        "/api/v1/auth/login",
        json={"email": "sec.e2e@lina.com.br", "password": "SecE2ePassword123!"},
    )
    sec_headers = {"Authorization": f"Bearer {sec_login.json()['access_token']}"}

    inc_resp = client.post(
        "/api/v1/incidents",
        headers=sec_headers,
        json={
            "title": "Link comprometido em campanha externa",
            "description": "Contenção executada em 12 minutos com revogação imediata.",
            "severity": "critical",
            "affected_record_id": link_id,
            "revoke_affected_record": True,
            "revocation_reason": "Contenção emergencial protocolo 10-15 min",
        },
    )
    assert inc_resp.status_code == 201
    assert inc_resp.json()["status"] == "contained"

    # 7. Public LINA Verify now immediately marks the link as revoked
    v_link = client.post(
        "/api/v1/verify",
        json={
            "record_type": "link",
            "value": "https://ri.atlas-invest.com.br/comunicados/2026",
        },
    )
    assert v_link.status_code == 200
    assert v_link.json()["status"] == "unrecognized"
    assert v_link.json()["reason_code"] == "revoked"

    # 8. Audit trail contains full accountability sequence
    audit_resp = client.get("/api/v1/audit-logs?limit=50", headers=sec_headers)
    assert audit_resp.status_code == 200
    actions = {item["action"] for item in audit_resp.json()["items"]}
    assert {
        "LOGIN_SUCCESS",
        "USER_CREATED",
        "RECORD_CREATED",
        "RECORD_REVOKED",
        "INCIDENT_CREATED",
    }.issubset(actions)


def test_standardized_error_envelopes_across_status_codes(
    client: TestClient, viewer_user: User, make_auth_headers
) -> None:
    # 401 Unauthorized
    r401 = client.get("/api/v1/records")
    assert r401.status_code == 401
    assert r401.json()["error"]["code"] == "UNAUTHORIZED"

    # 403 Forbidden
    r403 = client.post(
        "/api/v1/records",
        headers=make_auth_headers(viewer_user),
        json={
            "record_type": "domain",
            "value": "forbidden.lina.com.br",
            "description": "Viewer não pode criar",
        },
    )
    assert r403.status_code == 403
    assert r403.json()["error"]["code"] == "FORBIDDEN"

    # 404 Not Found
    r404 = client.get(
        f"/api/v1/records/{uuid.uuid4()}",
        headers=make_auth_headers(viewer_user),
    )
    assert r404.status_code == 404
    assert r404.json()["error"]["code"] == "NOT_FOUND"

    # 422 Validation Error
    r422 = client.post("/api/v1/verify", json={"record_type": "invalid", "value": ""})
    assert r422.status_code == 422
    body = r422.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert isinstance(body["error"]["details"], list)
