"""Cryptographic canonicalization and Ed25519 digital signature service.

Private keys are NEVER stored in PostgreSQL or source code; they are loaded
exclusively from protected environment variables or external secret files.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import uuid

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from app.core.config import Settings, get_settings
from app.core.exceptions import ServiceUnavailableError


@dataclass(frozen=True)
class SignatureResult:
    """Result returned when signing a canonical official record payload."""

    signature: str
    public_key_id: str
    algorithm: str
    payload_hash: str


def _normalize_pem_text(pem_text: str) -> bytes:
    """Handle PEM strings stored in .env with escaped literal \\n sequences."""
    return pem_text.replace("\\n", "\n").strip().encode("utf-8")


def build_canonical_payload(
    *,
    record_id: uuid.UUID,
    record_type: str,
    normalized_value: str,
    status: str,
    version: int,
    expires_at: datetime | None,
) -> str:
    """Build deterministic canonical JSON covering all security-relevant record fields."""
    expires_iso: str | None = None
    if expires_at is not None:
        if expires_at.tzinfo is None:
            expires_utc = expires_at.replace(tzinfo=timezone.utc)
        else:
            expires_utc = expires_at.astimezone(timezone.utc)
        expires_iso = expires_utc.isoformat()

    payload_obj = {
        "expires_at": expires_iso,
        "id": str(record_id),
        "normalized_value": normalized_value,
        "record_type": record_type,
        "status": status,
        "version": int(version),
    }
    return json.dumps(payload_obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_payload_hash(canonical_payload: str) -> str:
    """Return SHA-256 hex digest of the canonical payload."""
    return hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()


class SignatureService:
    """Ed25519 signing and verification service designed for modular extension."""

    ALGORITHM = "Ed25519"

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def _load_private_key(self) -> Ed25519PrivateKey:
        pem_bytes: bytes | None = None
        if self._settings.SIGNING_PRIVATE_KEY_PEM:
            raw_val = self._settings.SIGNING_PRIVATE_KEY_PEM
            raw = (
                raw_val.get_secret_value()
                if hasattr(raw_val, "get_secret_value")
                else str(raw_val)
            ).strip()
            if raw:
                pem_bytes = _normalize_pem_text(raw)
        elif self._settings.SIGNING_PRIVATE_KEY_FILE:
            key_path = Path(self._settings.SIGNING_PRIVATE_KEY_FILE)
            if key_path.is_file():
                pem_bytes = key_path.read_bytes()

        if not pem_bytes:
            raise ServiceUnavailableError(
                code="SIGNING_KEY_UNAVAILABLE",
                message="Serviço de assinatura digital não configurado no ambiente.",
            )

        key = serialization.load_pem_private_key(pem_bytes, password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise ServiceUnavailableError(
                code="SIGNING_KEY_INVALID",
                message="Chave privada configurada não é uma chave Ed25519 válida.",
            )
        return key

    def _load_trusted_public_keys(self) -> dict[str, Ed25519PublicKey]:
        keys: dict[str, Ed25519PublicKey] = {}

        # 1. Load rotated/historical trusted public keys map if provided
        for key_id, pem_str in self._settings.trusted_public_keys.items():
            pub = serialization.load_pem_public_key(_normalize_pem_text(pem_str))
            if isinstance(pub, Ed25519PublicKey):
                keys[key_id] = pub

        # 2. Load primary public key from inline PEM or file
        primary_pem: bytes | None = None
        if self._settings.SIGNING_PUBLIC_KEY_PEM and self._settings.SIGNING_PUBLIC_KEY_PEM.strip():
            primary_pem = _normalize_pem_text(self._settings.SIGNING_PUBLIC_KEY_PEM)
        elif self._settings.SIGNING_PUBLIC_KEY_FILE:
            pub_path = Path(self._settings.SIGNING_PUBLIC_KEY_FILE)
            if pub_path.is_file():
                primary_pem = pub_path.read_bytes()

        if primary_pem:
            pub = serialization.load_pem_public_key(primary_pem)
            if isinstance(pub, Ed25519PublicKey):
                keys[self._settings.SIGNING_PUBLIC_KEY_ID] = pub
        elif (
            self._settings.SIGNING_PUBLIC_KEY_ID not in keys
            and (
                self._settings.SIGNING_PRIVATE_KEY_PEM
                or self._settings.SIGNING_PRIVATE_KEY_FILE
            )
        ):
            # Derive public key from configured private key if explicit public key not set
            try:
                priv = self._load_private_key()
                keys[self._settings.SIGNING_PUBLIC_KEY_ID] = priv.public_key()
            except ServiceUnavailableError:
                pass

        return keys

    def get_public_key_pem(self, public_key_id: str | None = None) -> tuple[str, str]:
        """Return (public_key_id, PEM string) for external/independent verification."""
        target_id = public_key_id or self._settings.SIGNING_PUBLIC_KEY_ID
        trusted = self._load_trusted_public_keys()
        pub = trusted.get(target_id)
        if pub is None:
            raise ServiceUnavailableError(
                code="PUBLIC_KEY_UNAVAILABLE",
                message="Chave pública de verificação não disponível.",
            )
        pem = pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")
        return target_id, pem

    def sign_payload(self, canonical_payload: str) -> SignatureResult:
        """Sign canonical UTF-8 payload using the configured Ed25519 private key."""
        private_key = self._load_private_key()
        raw_sig = private_key.sign(canonical_payload.encode("utf-8"))
        sig_b64 = base64.b64encode(raw_sig).decode("ascii")
        return SignatureResult(
            signature=sig_b64,
            public_key_id=self._settings.SIGNING_PUBLIC_KEY_ID,
            algorithm=self.ALGORITHM,
            payload_hash=compute_payload_hash(canonical_payload),
        )

    def verify_payload(
        self,
        *,
        canonical_payload: str,
        signature_b64: str,
        public_key_id: str,
        expected_payload_hash: str | None = None,
    ) -> bool:
        """Verify an Ed25519 signature against a trusted public key (fail-closed)."""
        if expected_payload_hash is not None:
            if compute_payload_hash(canonical_payload) != expected_payload_hash:
                return False

        trusted_keys = self._load_trusted_public_keys()
        public_key = trusted_keys.get(public_key_id)
        if public_key is None:
            return False

        try:
            raw_sig = base64.b64decode(signature_b64.encode("ascii"), validate=True)
            public_key.verify(raw_sig, canonical_payload.encode("utf-8"))
            return True
        except (ValueError, InvalidSignature):
            return False


def generate_ed25519_keypair_pem() -> tuple[str, str]:
    """Generate a new Ed25519 (private_pem, public_pem) pair for setup or tests."""
    private_key = Ed25519PrivateKey.generate()
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return private_pem, public_pem


def get_signature_service() -> SignatureService:
    """FastAPI dependency returning SignatureService."""
    return SignatureService()
