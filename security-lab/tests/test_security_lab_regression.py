"""Automated before-vs-after regression tests for the isolated LINA Security Lab.

Each test proves:
1. BEFORE (`v1.0.0-vulnerable`): controlled local reproduction confirms the vulnerability exists.
2. AFTER (`v1.1.0-secure`): the exact same attack payload is blocked and verified by regression test.

All tests execute strictly in-memory / local temp sandbox with 100% fictitious data.
"""

from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient

LAB_ROOT = Path(__file__).resolve().parents[1]
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from app.secure_app import create_secure_app
from app.vulnerable_app import create_vulnerable_app


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/lab/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return str(resp.json()["token"])


def test_lab_vuln_01_sql_injection_before_and_after(tmp_path: Path) -> None:
    sqli_payload = {"email": "admin@atlas-lab.local' --", "password": "anything_wrong"}

    # BEFORE (v1.0.0-vulnerable): SQL Injection bypasses authentication as admin
    vuln_client = TestClient(create_vulnerable_app(tmp_path / "vuln_01"))
    vuln_resp = vuln_client.post("/lab/login", json=sqli_payload)
    assert vuln_resp.status_code == 200
    assert vuln_resp.json()["authenticated"] is True
    assert vuln_resp.json()["user"]["role"] == "admin"

    # AFTER (v1.1.0-secure): Parameterized query blocks SQL Injection completely
    sec_client = TestClient(create_secure_app(tmp_path / "sec_01"))
    sec_resp = sec_client.post("/lab/login", json=sqli_payload)
    assert sec_resp.status_code == 401


def test_lab_vuln_02_broken_access_control_blockchain_update_before_and_after(
    tmp_path: Path,
) -> None:
    payload = {
        "record_key": "ATLAS-VAULT-1",
        "new_wallet": "0x9999999999999999999999999999999999999999",
    }

    # BEFORE (v1.0.0-vulnerable): Unauthenticated attacker spoofs X-User-Role: admin
    vuln_client = TestClient(create_vulnerable_app(tmp_path / "vuln_02"))
    vuln_resp = vuln_client.post(
        "/lab/admin/blockchain/update",
        headers={"X-User-Role": "admin"},
        json=payload,
    )
    assert vuln_resp.status_code == 200
    assert vuln_resp.json()["status"] == "updated"

    # AFTER (v1.1.0-secure): Spoofed header rejected (401); non-admin JWT rejected (403); real admin allowed (200)
    sec_client = TestClient(create_secure_app(tmp_path / "sec_02"))
    spoof_resp = sec_client.post(
        "/lab/admin/blockchain/update",
        headers={"X-User-Role": "admin"},
        json=payload,
    )
    assert spoof_resp.status_code == 401

    investor_token = _login(sec_client, "investidor@atlas-lab.local", "Investidor123!")
    investor_resp = sec_client.post(
        "/lab/admin/blockchain/update",
        headers={"Authorization": f"Bearer {investor_token}", "X-User-Role": "admin"},
        json=payload,
    )
    assert investor_resp.status_code == 403

    admin_token = _login(sec_client, "admin@atlas-lab.local", "LabAdmin2026!")
    admin_resp = sec_client.post(
        "/lab/admin/blockchain/update",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=payload,
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json()["status"] == "updated"


def test_lab_vuln_03_path_traversal_and_unsafe_upload_before_and_after(
    tmp_path: Path,
) -> None:
    vuln_dir = tmp_path / "vuln_03" / "uploads"
    vuln_client = TestClient(create_vulnerable_app(vuln_dir))

    # BEFORE (v1.0.0-vulnerable): "../escaped_poc.html" writes outside uploads directory!
    traversal_resp = vuln_client.post(
        "/lab/documents/upload",
        json={"filename": "../escaped_poc.html", "content": "<script>poc</script>"},
    )
    assert traversal_resp.status_code == 200
    escaped_file = (vuln_dir.parent / "escaped_poc.html").resolve()
    assert escaped_file.exists()

    # AFTER (v1.1.0-secure): Traversal and .html extension both rejected; valid .txt sandboxed with UUID
    sec_dir = tmp_path / "sec_03" / "uploads"
    sec_client = TestClient(create_secure_app(sec_dir))
    investor_token = _login(sec_client, "investidor@atlas-lab.local", "Investidor123!")
    headers = {"Authorization": f"Bearer {investor_token}"}

    blocked_traversal = sec_client.post(
        "/lab/documents/upload",
        headers=headers,
        json={"filename": "../escaped_poc.txt", "content": "attempt"},
    )
    assert blocked_traversal.status_code == 422
    assert not (sec_dir.parent / "escaped_poc.txt").exists()

    blocked_ext = sec_client.post(
        "/lab/documents/upload",
        headers=headers,
        json={"filename": "payload.html", "content": "<script>poc</script>"},
    )
    assert blocked_ext.status_code == 422

    allowed = sec_client.post(
        "/lab/documents/upload",
        headers=headers,
        json={"filename": "comprovante.txt", "content": "Documento ficticio valido"},
    )
    assert allowed.status_code == 200
    saved = sec_dir / allowed.json()["safe_filename"]
    assert saved.exists()
    assert saved.resolve().parent == sec_dir.resolve()


def test_lab_vuln_04_plaintext_password_and_sql_leak_before_and_after(
    tmp_path: Path,
) -> None:
    vuln_app = create_vulnerable_app(tmp_path / "vuln_04")
    vuln_client = TestClient(vuln_app)

    # BEFORE: Plaintext password exists in DB and SQL syntax error leaks executed SQL
    vuln_pw = vuln_app.state.db.execute(
        "SELECT password FROM lab_users WHERE email = 'admin@atlas-lab.local'"
    ).fetchone()[0]
    assert vuln_pw == "LabAdmin2026!"

    leak_resp = vuln_client.post("/lab/login", json={"email": "a'b", "password": "x"})
    assert leak_resp.status_code == 500
    assert "SELECT id, email, role FROM lab_users" in leak_resp.text

    # AFTER: Argon2id hash stored and malformed input never triggers SQL error or leaks SQL
    sec_app = create_secure_app(tmp_path / "sec_04")
    sec_client = TestClient(sec_app)

    sec_hash = sec_app.state.db.execute(
        "SELECT password_hash FROM lab_users WHERE email = 'admin@atlas-lab.local'"
    ).fetchone()[0]
    assert sec_hash.startswith("$argon2id$")
    assert "LabAdmin2026!" not in sec_hash

    safe_resp = sec_client.post("/lab/login", json={"email": "a'b", "password": "x"})
    assert safe_resp.status_code == 401
    assert "SELECT" not in safe_resp.text


def test_lab_vuln_05_audit_trail_and_unauthenticated_log_exposure_before_and_after(
    tmp_path: Path,
) -> None:
    # BEFORE: Anyone reads internal debug logs leaking fictitious secret without auth
    vuln_client = TestClient(create_vulnerable_app(tmp_path / "vuln_05"))
    vuln_logs = vuln_client.get("/lab/admin/logs")
    assert vuln_logs.status_code == 200
    assert "INTERNAL_DEBUG_SECRET" in vuln_logs.text

    # AFTER: Logs require admin JWT, leak zero secrets, and record critical blockchain mutations
    sec_client = TestClient(create_secure_app(tmp_path / "sec_05"))
    assert sec_client.get("/lab/admin/logs").status_code == 401

    investor_token = _login(sec_client, "investidor@atlas-lab.local", "Investidor123!")
    assert (
        sec_client.get(
            "/lab/admin/logs", headers={"Authorization": f"Bearer {investor_token}"}
        ).status_code
        == 403
    )

    admin_token = _login(sec_client, "admin@atlas-lab.local", "LabAdmin2026!")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    sec_client.post(
        "/lab/admin/blockchain/update",
        headers=admin_headers,
        json={
            "record_key": "ATLAS-VAULT-1",
            "new_wallet": "0x2222222222222222222222222222222222222222",
        },
    )

    logs_resp = sec_client.get("/lab/admin/logs", headers=admin_headers)
    assert logs_resp.status_code == 200
    assert "INTERNAL_DEBUG_SECRET" not in logs_resp.text
    actions = {entry["action"] for entry in logs_resp.json()["logs"]}
    assert "BLOCKCHAIN_REGISTRY_UPDATED" in actions
