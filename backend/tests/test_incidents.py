"""Tests for Incident Response workflow (0-30 min protocol) and Audit Logs."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.database.models import User


def test_incident_with_containment_revokes_record(
    client: TestClient,
    operator_user: User,
    security_user: User,
    viewer_user: User,
    make_auth_headers,
) -> None:
    rec = client.post(
        "/api/v1/records",
        headers=make_auth_headers(operator_user),
        json={
            "record_type": "link",
            "value": "https://invest.lina.com.br/oferta-2026",
            "description": "Link da oferta pública 2026",
        },
    ).json()

    # Viewer cannot create incidents
    assert (
        client.post(
            "/api/v1/incidents",
            headers=make_auth_headers(viewer_user),
            json={
                "title": "Tentativa não autorizada",
                "description": "Viewer não deve criar incidente",
                "severity": "low",
            },
        ).status_code
        == 403
    )

    # Operator cannot trigger record revocation during incident creation
    assert (
        client.post(
            "/api/v1/incidents",
            headers=make_auth_headers(operator_user),
            json={
                "title": "Suspeita de comprometimento",
                "description": "Operador tentando revogar direto",
                "severity": "high",
                "affected_record_id": rec["id"],
                "revoke_affected_record": True,
            },
        ).status_code
        == 403
    )

    # Security triggers containment + revocation atomically
    inc_resp = client.post(
        "/api/v1/incidents",
        headers=make_auth_headers(security_user),
        json={
            "title": "Domínio redirecionado detectado",
            "description": "Detectado redirecionamento malicioso no link oficial.",
            "severity": "critical",
            "affected_record_id": rec["id"],
            "revoke_affected_record": True,
            "revocation_reason": "Contenção emergencial 10-15 min",
        },
    )
    assert inc_resp.status_code == 201
    incident = inc_resp.json()
    assert incident["status"] == "contained"
    assert incident["response_phase"] == "10_15_containment"

    # Linked record is now revoked in LINA Verify
    verify_resp = client.post(
        "/api/v1/verify",
        json={"record_type": "link", "value": "https://invest.lina.com.br/oferta-2026"},
    )
    assert verify_resp.json()["status"] == "unrecognized"
    assert verify_resp.json()["reason_code"] == "revoked"

    # Progress incident to resolved
    patch_resp = client.patch(
        f"/api/v1/incidents/{incident['id']}",
        headers=make_auth_headers(security_user),
        json={"status": "resolved", "response_phase": "post_incident"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["resolved_at"] is not None


def test_audit_logs_rbac_and_entries(
    client: TestClient,
    security_user: User,
    operator_user: User,
    make_auth_headers,
) -> None:
    client.post(
        "/api/v1/records",
        headers=make_auth_headers(operator_user),
        json={
            "record_type": "domain",
            "value": "audit.lina.com.br",
            "description": "Domínio para teste de auditoria",
        },
    )

    # Operator cannot read audit logs
    assert (
        client.get(
            "/api/v1/audit-logs", headers=make_auth_headers(operator_user)
        ).status_code
        == 403
    )

    # Security can read audit logs and sees RECORD_CREATED
    audit_resp = client.get(
        "/api/v1/audit-logs?action=RECORD_CREATED",
        headers=make_auth_headers(security_user),
    )
    assert audit_resp.status_code == 200
    data = audit_resp.json()
    assert data["total"] >= 1
    assert data["items"][0]["action"] == "RECORD_CREATED"
