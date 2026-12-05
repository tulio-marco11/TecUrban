"""Cryptographic key management with strict separation between signing and verification.

Integrated from Agente 3 (seguranca_criptografia) into the unified LINA backend:
- Private signing keys are NEVER stored in PostgreSQL or exposed to public verification routes.
- Verification relies solely on VerifierKeyStore holding trusted Ed25519 public keys.
- Signing relies on SigningKeyProvider abstraction ready for KMS/Vault/Secret Manager integration.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import base64
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


class KeyManagementError(Exception):
    """Raised when cryptographic keys are missing, malformed, or untrusted."""


@dataclass(frozen=True)
class PublicKeyMetadata:
    """Public metadata for a trusted verification key (safe to expose)."""

    key_id: str
    algorithm: str
    public_key_b64: str
    public_key_pem: str
    active: bool = True
    description: str = ""
    created_at: datetime | None = None


def generate_ed25519_keypair() -> tuple[Ed25519PrivateKey, Ed25519PublicKey]:
    """Generate a fresh Ed25519 keypair."""
    private_key = Ed25519PrivateKey.generate()
    return private_key, private_key.public_key()


def serialize_public_key_pem(public_key: Ed25519PublicKey) -> str:
    """Serialize an Ed25519 public key to UTF-8 PEM format."""
    return public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")


def serialize_public_key_b64(public_key: Ed25519PublicKey) -> str:
    """Serialize an Ed25519 public key to standard base64 raw 32-byte format."""
    raw = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


def serialize_private_key_pem(private_key: Ed25519PrivateKey) -> str:
    """Serialize an Ed25519 private key to unencrypted PKCS8 PEM (dev/test isolation only)."""
    return private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")


def load_public_key(key_material: str) -> Ed25519PublicKey:
    """Load an Ed25519 public key from PEM (supporting escaped \\n) or raw base64."""
    cleaned = key_material.replace("\\n", "\n").strip()
    if not cleaned:
        raise KeyManagementError("Public key material cannot be empty.")

    try:
        if "BEGIN PUBLIC KEY" in cleaned:
            loaded = serialization.load_pem_public_key(cleaned.encode("utf-8"))
            if not isinstance(loaded, Ed25519PublicKey):
                raise KeyManagementError("Provided PEM key is not an Ed25519 public key.")
            return loaded

        raw = base64.b64decode(cleaned, validate=True)
        if len(raw) != 32:
            raise KeyManagementError("Raw Ed25519 public key must be exactly 32 bytes.")
        return Ed25519PublicKey.from_public_bytes(raw)
    except KeyManagementError:
        raise
    except Exception as exc:
        raise KeyManagementError("Invalid Ed25519 public key format.") from exc


def load_private_key_pem(pem_material: str) -> Ed25519PrivateKey:
    """Load an Ed25519 private key from PKCS8 PEM material."""
    cleaned = pem_material.replace("\\n", "\n").strip()
    if not cleaned:
        raise KeyManagementError("Private key material cannot be empty.")
    try:
        loaded = serialization.load_pem_private_key(
            cleaned.encode("utf-8"),
            password=None,
        )
        if not isinstance(loaded, Ed25519PrivateKey):
            raise KeyManagementError("Provided PEM key is not an Ed25519 private key.")
        return loaded
    except KeyManagementError:
        raise
    except Exception as exc:
        raise KeyManagementError("Invalid Ed25519 private key format.") from exc


class VerifierKeyStore:
    """Public-only trust store used exclusively for verifying signatures."""

    def __init__(self) -> None:
        self._keys: dict[str, tuple[Ed25519PublicKey, PublicKeyMetadata]] = {}

    def register_key(
        self,
        key_id: str,
        public_key: Ed25519PublicKey,
        *,
        active: bool = True,
        description: str = "",
        created_at: datetime | None = None,
    ) -> PublicKeyMetadata:
        cleaned_id = key_id.strip()
        if not cleaned_id:
            raise KeyManagementError("Public key_id cannot be empty.")
        meta = PublicKeyMetadata(
            key_id=cleaned_id,
            algorithm="Ed25519",
            public_key_b64=serialize_public_key_b64(public_key),
            public_key_pem=serialize_public_key_pem(public_key),
            active=active,
            description=description,
            created_at=created_at or datetime.now(timezone.utc),
        )
        self._keys[cleaned_id] = (public_key, meta)
        return meta

    def register_key_material(
        self,
        key_id: str,
        key_material: str,
        *,
        active: bool = True,
        description: str = "",
    ) -> PublicKeyMetadata:
        return self.register_key(
            key_id=key_id,
            public_key=load_public_key(key_material),
            active=active,
            description=description,
        )

    def get_public_key(self, key_id: str) -> Ed25519PublicKey:
        entry = self._keys.get(key_id)
        if entry is None:
            raise KeyManagementError(f"Unknown or untrusted public_key_id: {key_id}")
        public_key, meta = entry
        if not meta.active:
            raise KeyManagementError(f"Public key {key_id} is inactive/retired.")
        return public_key

    def has_key(self, key_id: str) -> bool:
        entry = self._keys.get(key_id)
        return entry is not None and entry[1].active

    def list_metadata(self) -> list[PublicKeyMetadata]:
        return [meta for _, meta in self._keys.values()]

    @classmethod
    def from_json(cls, raw_json: str) -> VerifierKeyStore:
        store = cls()
        if not raw_json or raw_json.strip() in ("", "{}"):
            return store
        try:
            mapping = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise KeyManagementError("Invalid JSON in trusted public keys configuration.") from exc
        if not isinstance(mapping, dict):
            raise KeyManagementError("Trusted public keys configuration must be a JSON object.")
        for key_id, material in mapping.items():
            if not isinstance(key_id, str) or not isinstance(material, str):
                raise KeyManagementError("Each key entry must map string key_id to string key material.")
            store.register_key_material(key_id, material)
        return store


class SigningKeyProvider(ABC):
    """Abstract interface for signing operations (KMS, HSM, Vault, or isolated local key)."""

    @property
    @abstractmethod
    def key_id(self) -> str:
        """Identifier of the active signing key."""

    @abstractmethod
    def sign(self, payload: bytes) -> bytes:
        """Produce raw Ed25519 signature bytes over `payload`."""

    @abstractmethod
    def public_key(self) -> Ed25519PublicKey:
        """Return the corresponding Ed25519 public key."""


class LocalEd25519SigningProvider(SigningKeyProvider):
    """Isolated local Ed25519 signing provider loaded from protected env or external file."""

    def __init__(self, key_id: str, private_key: Ed25519PrivateKey) -> None:
        cleaned_id = key_id.strip()
        if not cleaned_id:
            raise KeyManagementError("Signing key_id cannot be empty.")
        self._key_id = cleaned_id
        self._private_key = private_key

    def __repr__(self) -> str:
        return f"LocalEd25519SigningProvider(key_id={self._key_id!r})"

    @property
    def key_id(self) -> str:
        return self._key_id

    def sign(self, payload: bytes) -> bytes:
        return self._private_key.sign(payload)

    def public_key(self) -> Ed25519PublicKey:
        return self._private_key.public_key()

    @classmethod
    def from_pem(cls, key_id: str, pem_material: str) -> LocalEd25519SigningProvider:
        return cls(key_id=key_id, private_key=load_private_key_pem(pem_material))

    @classmethod
    def from_pem_file(cls, key_id: str, pem_path: str | Path) -> LocalEd25519SigningProvider:
        path = Path(pem_path)
        if not path.is_file():
            raise KeyManagementError(f"Signing private key file not found: {path}")
        return cls.from_pem(key_id=key_id, pem_material=path.read_text(encoding="utf-8"))


class SecretManagerSigningProvider(SigningKeyProvider, ABC):
    """Extension point for remote Secret Managers / KMS / HSM (AWS KMS, GCP KMS, Vault)."""
