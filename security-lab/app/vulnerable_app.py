"""LINA Security Lab — Fictitious Investor Portal (v1.0.0-vulnerable).

WARNING: DELIBERATELY VULNERABLE TRAINING APPLICATION.
- For LOCAL, ISOLATED educational and Hackathon demonstration use ONLY.
- Uses 100% fictitious data in an isolated in-memory SQLite database.
- NEVER expose this service on public network interfaces (bind 127.0.0.1 only).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import tempfile
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

APP_VERSION = "1.0.0-vulnerable"


class LoginPayload(BaseModel):
    email: str
    password: str


class DocumentUploadPayload(BaseModel):
    filename: str
    content: str


class BlockchainUpdatePayload(BaseModel):
    record_key: str
    new_wallet: str


def create_vulnerable_app(upload_root: Path | None = None) -> FastAPI:
    """Create an isolated vulnerable FastAPI training app with fictitious data."""
    app = FastAPI(
        title="Atlas Invest Lab (VULNERABLE — Local Training Only)",
        version=APP_VERSION,
    )

    sandbox_dir = upload_root or Path(tempfile.mkdtemp(prefix="lina_lab_vuln_"))
    sandbox_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE lab_users (id INTEGER PRIMARY KEY, email TEXT, password TEXT, role TEXT)"
    )
    cur.execute(
        "CREATE TABLE lab_documents (id INTEGER PRIMARY KEY, owner_email TEXT, filename TEXT, path TEXT)"
    )
    cur.execute(
        "CREATE TABLE test_blockchain_registry (record_key TEXT PRIMARY KEY, wallet TEXT, tx_hash TEXT, updated_at TEXT)"
    )
    # LAB-VULN-04: Plaintext passwords stored directly in database
    cur.execute(
        "INSERT INTO lab_users (email, password, role) VALUES "
        "('admin@atlas-lab.local', 'LabAdmin2026!', 'admin'), "
        "('investidor@atlas-lab.local', 'Investidor123!', 'investor')"
    )
    cur.execute(
        "INSERT INTO test_blockchain_registry (record_key, wallet, tx_hash, updated_at) VALUES "
        "('ATLAS-VAULT-1', '0x1111111111111111111111111111111111111111', '0xtest_tx_genesis', '2026-12-01T00:00:00Z')"
    )
    conn.commit()

    internal_logs: list[dict[str, Any]] = [
        {
            "event": "BOOT",
            "detail": "Fictitious lab started with INTERNAL_DEBUG_SECRET=lab-fictitious-secret-000",
        }
    ]
    app.state.db = conn
    app.state.upload_dir = sandbox_dir

    @app.get("/lab/info")
    def lab_info() -> dict[str, Any]:
        return {
            "app": "Atlas Invest Lab",
            "version": APP_VERSION,
            "isolated": True,
            "fictitious_data_only": True,
        }

    # LAB-VULN-01: SQL Injection via string interpolation + LAB-VULN-04 plaintext password
    @app.post("/lab/login")
    def vulnerable_login(payload: LoginPayload) -> dict[str, Any]:
        query = (
            "SELECT id, email, role FROM lab_users "
            f"WHERE email = '{payload.email}' AND password = '{payload.password}'"
        )
        try:
            row = conn.execute(query).fetchone()
        except sqlite3.Error as exc:
            # LAB-VULN-04: Leaks raw SQL query and internal error message
            return JSONResponse(
                status_code=500,
                content={"error": str(exc), "executed_sql": query},
            )
        if not row:
            raise HTTPException(status_code=401, detail="Credenciais inválidas")
        return {
            "authenticated": True,
            "user": {"id": row["id"], "email": row["email"], "role": row["role"]},
            "token": f"unsigned-lab-token-{row['role']}",
        }

    # LAB-VULN-02: Broken Access Control — trusts client-supplied X-User-Role header
    @app.post("/lab/admin/blockchain/update")
    def vulnerable_blockchain_update(
        payload: BlockchainUpdatePayload,
        x_user_role: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if x_user_role != "admin":
            raise HTTPException(status_code=403, detail="Somente admin")

        now = datetime.now(timezone.utc).isoformat()
        fake_tx = f"0xsim_tx_{abs(hash((payload.record_key, payload.new_wallet))) % 10**12:012x}"
        conn.execute(
            "INSERT OR REPLACE INTO test_blockchain_registry (record_key, wallet, tx_hash, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (payload.record_key, payload.new_wallet, fake_tx, now),
        )
        conn.commit()
        # LAB-VULN-05: No audit log written for critical blockchain registry mutation!
        return {
            "status": "updated",
            "record_key": payload.record_key,
            "wallet": payload.new_wallet,
            "simulated_tx_hash": fake_tx,
        }

    # LAB-VULN-03: Path Traversal & unrestricted file extension on document upload
    @app.post("/lab/documents/upload")
    def vulnerable_upload(payload: DocumentUploadPayload) -> dict[str, Any]:
        # Unsanitized path join allows "../escape.txt" and executable/HTML extensions
        target_path = sandbox_dir / payload.filename
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(payload.content, encoding="utf-8")
        conn.execute(
            "INSERT INTO lab_documents (owner_email, filename, path) VALUES (?, ?, ?)",
            ("investidor@atlas-lab.local", payload.filename, str(target_path)),
        )
        conn.commit()
        return {
            "uploaded": True,
            "saved_path": str(target_path.resolve()),
        }

    # LAB-VULN-05: Unauthenticated exposure of internal debug logs containing secrets
    @app.get("/lab/admin/logs")
    def vulnerable_logs() -> dict[str, Any]:
        return {"logs": internal_logs}

    return app
