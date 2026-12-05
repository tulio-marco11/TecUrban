"""LINA Security Lab — Fictitious Investor Portal (v1.1.0-secure).

Remediated version of the isolated training application fixing all 5 vulnerabilities
demonstrated in `vulnerable_app.py` (v1.0.0-vulnerable):
- LAB-VULN-01 FIXED: Parameterized SQL queries only (zero string concatenation).
- LAB-VULN-02 FIXED: Signed JWT + server-side RBAC (ignores client X-User-Role headers).
- LAB-VULN-03 FIXED: Extension allowlist, size limit, UUID filename, and Path.resolve() jail.
- LAB-VULN-04 FIXED: Argon2id password hashes + sanitized error responses (zero SQL/secret leaks).
- LAB-VULN-05 FIXED: Immutable audit log on critical actions + admin-only JWT protection on logs.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile
from typing import Any
import uuid

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from pydantic import BaseModel, Field

APP_VERSION = "1.1.0-secure"
ALLOWED_EXTENSIONS = {".pdf", ".txt"}
MAX_CONTENT_BYTES = 100_000
EVM_WALLET_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")


class LoginPayload(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class DocumentUploadPayload(BaseModel):
    filename: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=MAX_CONTENT_BYTES)


class BlockchainUpdatePayload(BaseModel):
    record_key: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_-]+$")
    new_wallet: str = Field(min_length=42, max_length=42)


def create_secure_app(upload_root: Path | None = None) -> FastAPI:
    """Create the remediated local training app with all 5 vulnerabilities fixed."""
    app = FastAPI(
        title="Atlas Invest Lab (SECURE — Remediated v1.1.0)",
        version=APP_VERSION,
    )

    sandbox_dir = (upload_root or Path(tempfile.mkdtemp(prefix="lina_lab_secure_"))).resolve()
    sandbox_dir.mkdir(parents=True, exist_ok=True)

    jwt_secret = secrets.token_urlsafe(48)
    hasher = PasswordHasher(type=Type.ID)
    bearer = HTTPBearer(auto_error=False)

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE lab_users (id INTEGER PRIMARY KEY, email TEXT UNIQUE, password_hash TEXT, role TEXT)"
    )
    cur.execute(
        "CREATE TABLE lab_documents (id INTEGER PRIMARY KEY, owner_email TEXT, safe_filename TEXT, stored_path TEXT)"
    )
    cur.execute(
        "CREATE TABLE test_blockchain_registry (record_key TEXT PRIMARY KEY, wallet TEXT, tx_hash TEXT, updated_at TEXT)"
    )
    cur.execute(
        "CREATE TABLE lab_audit_logs (id TEXT PRIMARY KEY, actor_email TEXT, action TEXT, resource TEXT, created_at TEXT)"
    )

    # LAB-VULN-04 FIXED: Argon2id hashes instead of plaintext passwords
    cur.execute(
        "INSERT INTO lab_users (email, password_hash, role) VALUES (?, ?, ?)",
        ("admin@atlas-lab.local", hasher.hash("LabAdmin2026!"), "admin"),
    )
    cur.execute(
        "INSERT INTO lab_users (email, password_hash, role) VALUES (?, ?, ?)",
        ("investidor@atlas-lab.local", hasher.hash("Investidor123!"), "investor"),
    )
    cur.execute(
        "INSERT INTO test_blockchain_registry (record_key, wallet, tx_hash, updated_at) VALUES (?, ?, ?, ?)",
        (
            "ATLAS-VAULT-1",
            "0x1111111111111111111111111111111111111111",
            "0xtest_tx_genesis",
            "2026-12-01T00:00:00Z",
        ),
    )
    conn.commit()

    app.state.db = conn
    app.state.upload_dir = sandbox_dir

    def _audit(actor_email: str, action: str, resource: str) -> None:
        conn.execute(
            "INSERT INTO lab_audit_logs (id, actor_email, action, resource, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                str(uuid.uuid4()),
                actor_email,
                action,
                resource,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    def _get_current_user(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    ) -> dict[str, Any]:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Autenticação obrigatória.",
            )
        try:
            payload = jwt.decode(
                credentials.credentials,
                jwt_secret,
                algorithms=["HS256"],
                options={"require": ["sub", "role", "exp"]},
            )
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token inválido ou expirado.",
            ) from exc
        return {"email": str(payload["sub"]), "role": str(payload["role"])}

    def _require_admin(user: dict[str, Any] = Depends(_get_current_user)) -> dict[str, Any]:
        if user["role"] != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso restrito a administradores.",
            )
        return user

    # LAB-VULN-04 FIXED: Never expose raw SQL or stack traces on unexpected errors
    @app.exception_handler(Exception)
    async def sanitized_error_handler(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_SERVER_ERROR", "message": "Erro interno seguro."}},
        )

    @app.get("/lab/info")
    def lab_info() -> dict[str, Any]:
        return {
            "app": "Atlas Invest Lab",
            "version": APP_VERSION,
            "isolated": True,
            "fictitious_data_only": True,
        }

    # LAB-VULN-01 + LAB-VULN-04 FIXED: Parameterized SQL + Argon2id verification + signed JWT
    @app.post("/lab/login")
    def secure_login(payload: LoginPayload) -> dict[str, Any]:
        email = payload.email.strip().lower()
        row = conn.execute(
            "SELECT id, email, password_hash, role FROM lab_users WHERE email = ?",
            (email,),
        ).fetchone()

        valid = False
        if row is not None:
            try:
                valid = hasher.verify(row["password_hash"], payload.password)
            except (VerifyMismatchError, VerificationError, InvalidHashError):
                valid = False

        if not valid or row is None:
            _audit(email, "LOGIN_FAILED", "lab_users")
            conn.commit()
            raise HTTPException(status_code=401, detail="Credenciais inválidas.")

        now = datetime.now(timezone.utc)
        token = jwt.encode(
            {
                "sub": row["email"],
                "role": row["role"],
                "iat": int(now.timestamp()),
                "exp": int((now + timedelta(minutes=30)).timestamp()),
            },
            jwt_secret,
            algorithm="HS256",
        )
        _audit(row["email"], "LOGIN_SUCCESS", f"lab_users:{row['id']}")
        conn.commit()
        return {
            "authenticated": True,
            "user": {"id": row["id"], "email": row["email"], "role": row["role"]},
            "token": token,
        }

    # LAB-VULN-02 + LAB-VULN-05 FIXED: Server-side JWT RBAC + wallet validation + audit trail
    @app.post("/lab/admin/blockchain/update")
    def secure_blockchain_update(
        payload: BlockchainUpdatePayload,
        admin: dict[str, Any] = Depends(_require_admin),
    ) -> dict[str, Any]:
        if not EVM_WALLET_RE.match(payload.new_wallet):
            raise HTTPException(status_code=422, detail="Endereço de carteira EVM inválido.")

        now = datetime.now(timezone.utc).isoformat()
        canonical_wallet = payload.new_wallet.lower()
        fake_tx = f"0xsim_tx_{uuid.uuid4().hex[:16]}"

        conn.execute(
            "INSERT OR REPLACE INTO test_blockchain_registry (record_key, wallet, tx_hash, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (payload.record_key, canonical_wallet, fake_tx, now),
        )
        _audit(admin["email"], "BLOCKCHAIN_REGISTRY_UPDATED", f"registry:{payload.record_key}")
        conn.commit()

        return {
            "status": "updated",
            "record_key": payload.record_key,
            "wallet": canonical_wallet,
            "simulated_tx_hash": fake_tx,
        }

    # LAB-VULN-03 FIXED: Allowlist extension, reject path separators, UUID filename, Path.resolve() check
    @app.post("/lab/documents/upload")
    def secure_upload(
        payload: DocumentUploadPayload,
        user: dict[str, Any] = Depends(_get_current_user),
    ) -> dict[str, Any]:
        if "/" in payload.filename or "\\" in payload.filename or ".." in payload.filename:
            raise HTTPException(
                status_code=422,
                detail="Nome de arquivo inválido: separadores de diretório não são permitidos.",
            )

        ext = Path(payload.filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=422,
                detail="Extensão de arquivo não permitida (somente .pdf e .txt).",
            )

        safe_name = f"{uuid.uuid4().hex}{ext}"
        target_path = (sandbox_dir / safe_name).resolve()
        if target_path.parent != sandbox_dir:
            raise HTTPException(status_code=400, detail="Caminho de destino não permitido.")

        target_path.write_text(payload.content, encoding="utf-8")
        conn.execute(
            "INSERT INTO lab_documents (owner_email, safe_filename, stored_path) VALUES (?, ?, ?)",
            (user["email"], safe_name, str(target_path)),
        )
        _audit(user["email"], "DOCUMENT_UPLOADED", f"documents:{safe_name}")
        conn.commit()
        return {"uploaded": True, "safe_filename": safe_name}

    # LAB-VULN-05 FIXED: Protected by admin JWT, returns structured audit logs without secrets
    @app.get("/lab/admin/logs")
    def secure_logs(
        _admin: dict[str, Any] = Depends(_require_admin),
    ) -> dict[str, Any]:
        rows = conn.execute(
            "SELECT id, actor_email, action, resource, created_at FROM lab_audit_logs ORDER BY created_at DESC"
        ).fetchall()
        return {"logs": [dict(row) for row in rows]}

    return app
