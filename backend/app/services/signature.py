"""Cryptographic canonicalization (`lina-record-v1`) and Ed25519 digital signature service.

Security guarantees (unified with Agente 3 — CRYPTO_CONTRACT):
- Domain-separated UTF-8 signing bytes: b"LINA-OFFICIAL-RECORD-V1\\n" + canonical_json.
- Canonical JSON covers all integrity-critical fields: format_version, id, record_type,
  normalized_value, description, status, created_at, expires_at, version, and public_key_id.
- Private keys are NEVER stored in PostgreSQL or source code; signing and verification
  are strictly separated via SigningKeyProvider and VerifierKeyStore.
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

from app.core.config import Settings, get_settings
from app.core.exceptions import ServiceUnavailableError
from app.core.keys import (
    KeyManagementError,
    LocalEd25519SigningProvider,
    SigningKeyProvider,
    VerifierKeyStore,
    generate_ed25519_keypair,
    serialize_private_key_pem,
    serialize_public_key_pem,
)

CANONICAL_FORMAT_VERSION = "lina-record-v1"
SIGNATURE_DOMAIN_PREFIX = b"LINA-OFFICIAL-RECORD-V1\n"
SIGNATURE_ALGORITHM = "Ed25519"
ED25519_SIGNATURE_BYTES = 64


@dataclass(frozen=True)
class SignatureResult:
    """Result returned when signing a canonical official record payload."""

    signature: str
    public_key_id: str
    algorithm: str
    payload_hash: str
    format_version: str = CANONICAL_FORMAT_VERSION


def _format_utc_timestamp(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    utc_dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def build_canonical_payload(
    *,
    record_id: uuid.UUID,
    record_type: str,
    normalized_value: str,
    status: str,
    version: int,
    expires_at: datetime | None,
    description: str = "",
    created_at: datetime | None = None,
    public_key_id: str = "",
    format_version: str = CANONICAL_FORMAT_VERSION,
) -> str:
    """Build deterministic canonical JSON covering all security-relevant record fields."""
    payload_obj = {
        "created_at": _format_utc_timestamp(created_at),
        "description": description.strip(),
        "expires_at": _format_utc_timestamp(expires_at),
        "format_version": format_version,
        "id": str(record_id).lower(),
        "normalized_value": normalized_value,
        "public_key_id": public_key_id.strip(),
        "record_type": record_type,
        "status": status,
        "version": int(version),
    }
    return json.dumps(payload_obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def build_signing_bytes(canonical_payload: str) -> bytes:
    """Prepend the domain-separation prefix to canonical UTF-8 JSON bytes."""
    return SIGNATURE_DOMAIN_PREFIX + canonical_payload.encode("utf-8")


def compute_payload_hash(canonical_payload: str) -> str:
    """Return SHA-256 hex digest of the domain-separated signing bytes."""
    return hashlib.sha256(build_signing_bytes(canonical_payload)).hexdigest()


class SignatureService:
    """Ed25519 signing and verification service backed by SigningKeyProvider and VerifierKeyStore."""

    ALGORITHM = SIGNATURE_ALGORITHM

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        key_store: VerifierKeyStore | None = None,
        signing_provider: SigningKeyProvider | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._explicit_key_store = key_store
        self._explicit_signing_provider = signing_provider

    @property
    def active_public_key_id(self) -> str:
        if self._explicit_signing_provider is not None:
            return self._explicit_signing_provider.key_id
        return self._settings.SIGNING_PUBLIC_KEY_ID

    def _get_signing_provider(self) -> SigningKeyProvider:
        if self._explicit_signing_provider is not None:
            return self._explicit_signing_provider

        try:
            if self._settings.SIGNING_PRIVATE_KEY_PEM:
                raw_val = self._settings.SIGNING_PRIVATE_KEY_PEM
                raw = (
                    raw_val.get_secret_value()
                    if hasattr(raw_val, "get_secret_value")
                    else str(raw_val)
                ).strip()
                if raw:
                    return LocalEd25519SigningProvider.from_pem(
                        self._settings.SIGNING_PUBLIC_KEY_ID, raw
                    )
            elif self._settings.SIGNING_PRIVATE_KEY_FILE:
                key_path = Path(self._settings.SIGNING_PRIVATE_KEY_FILE)
                if key_path.is_file():
                    return LocalEd25519SigningProvider.from_pem_file(
                        self._settings.SIGNING_PUBLIC_KEY_ID, key_path
                    )
        except KeyManagementError as exc:
            raise ServiceUnavailableError(
                code="SIGNING_KEY_INVALID",
                message="Chave privada configurada não é uma chave Ed25519 válida.",
            ) from exc

        raise ServiceUnavailableError(
            code="SIGNING_KEY_UNAVAILABLE",
            message="Serviço de assinatura digital não configurado no ambiente.",
        )

    def _get_key_store(self) -> VerifierKeyStore:
        if self._explicit_key_store is not None:
            return self._explicit_key_store

        store = VerifierKeyStore()

        # 1. Load rotated/historical trusted public keys map if configured
        for key_id, pem_str in self._settings.trusted_public_keys.items():
            try:
                store.register_key_material(key_id, pem_str)
            except KeyManagementError:
                continue

        # 2. Load primary public key from inline PEM or file
        primary_material: str | None = None
        if self._settings.SIGNING_PUBLIC_KEY_PEM and self._settings.SIGNING_PUBLIC_KEY_PEM.strip():
            primary_material = self._settings.SIGNING_PUBLIC_KEY_PEM
        elif self._settings.SIGNING_PUBLIC_KEY_FILE:
            pub_path = Path(self._settings.SIGNING_PUBLIC_KEY_FILE)
            if pub_path.is_file():
                primary_material = pub_path.read_text(encoding="utf-8")

        if primary_material:
            store.register_key_material(
                self._settings.SIGNING_PUBLIC_KEY_ID, primary_material
            )
        elif not store.has_key(self._settings.SIGNING_PUBLIC_KEY_ID):
            # Derive public key from configured signing provider when explicit public key is omitted
            try:
                provider = self._get_signing_provider()
                store.register_key(provider.key_id, provider.public_key())
            except ServiceUnavailableError:
                pass

        return store

    def get_public_key_pem(self, public_key_id: str | None = None) -> tuple[str, str]:
        """Return (public_key_id, PEM string) for independent signature verification."""
        target_id = public_key_id or self.active_public_key_id
        store = self._get_key_store()
        try:
            pub = store.get_public_key(target_id)
        except KeyManagementError as exc:
            raise ServiceUnavailableError(
                code="PUBLIC_KEY_UNAVAILABLE",
                message="Chave pública de verificação não disponível.",
            ) from exc
        return target_id, serialize_public_key_pem(pub)

    def sign_payload(self, canonical_payload: str) -> SignatureResult:
        """Sign domain-separated canonical UTF-8 payload using Ed25519."""
        provider = self._get_signing_provider()
        signing_bytes = build_signing_bytes(canonical_payload)
        raw_sig = provider.sign(signing_bytes)
        if len(raw_sig) != ED25519_SIGNATURE_BYTES:
            raise ServiceUnavailableError(
                code="SIGNING_FAILED",
                message="Assinatura Ed25519 gerada com tamanho inválido.",
            )
        sig_b64 = base64.b64encode(raw_sig).decode("ascii")
        return SignatureResult(
            signature=sig_b64,
            public_key_id=provider.key_id,
            algorithm=self.ALGORITHM,
            payload_hash=compute_payload_hash(canonical_payload),
            format_version=CANONICAL_FORMAT_VERSION,
        )

    def verify_payload(
        self,
        *,
        canonical_payload: str,
        signature_b64: str,
        public_key_id: str,
        expected_payload_hash: str | None = None,
    ) -> bool:
        """Verify an Ed25519 signature against the public-only VerifierKeyStore (fail-closed)."""
        if expected_payload_hash is not None:
            if compute_payload_hash(canonical_payload) != expected_payload_hash:
                return False

        store = self._get_key_store()
        try:
            public_key = store.get_public_key(public_key_id)
        except KeyManagementError:
            return False

        try:
            raw_sig = base64.b64decode(signature_b64.encode("ascii"), validate=True)
            if len(raw_sig) != ED25519_SIGNATURE_BYTES:
                return False
            public_key.verify(raw_sig, build_signing_bytes(canonical_payload))
            return True
        except (ValueError, InvalidSignature):
            return False


def generate_ed25519_keypair_pem() -> tuple[str, str]:
    """Generate a new Ed25519 (private_pem, public_pem) pair for setup or tests."""
    private_key, public_key = generate_ed25519_keypair()
    return serialize_private_key_pem(private_key), serialize_public_key_pem(public_key)


def get_signature_service() -> SignatureService:
    """FastAPI dependency returning SignatureService."""
    return SignatureService()
