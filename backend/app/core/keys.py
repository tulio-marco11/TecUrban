"""Cryptographic key management with strict separation between signing and verification.

Security rules enforced by this module:
- Private signing keys are NEVER stored in the database or exposed to public verification routes.
- Verification relies solely on a VerifierKeyStore holding trusted Ed25519 public keys.
- Signing relies on a SigningKeyProvider abstraction ready for KMS/Vault/Secret Manager integration.
"""

from __future__ import annotations

import base64
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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
    created_at: Optional[datetime] = None


def generate_ed25519_keypair() -> Tuple[Ed25519PrivateKey, Ed25519PublicKey]:
    """Generate a fresh Ed25519 keypair."""
    private_key = Ed25519PrivateKey.generate()
    return private_key, private_key.public_key()


def serialize_public_key_pem(public_key: Ed25519PublicKey) -> str:
    """Serialize an Ed25519 public key to UTF-8 PEM format."""
    pem_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return pem_bytes.decode("utf-8")


def serialize_public_key_b64(public_key: Ed25519PublicKey) -> str:
    """Serialize an Ed25519 public key to URL-safe/standard base64 raw 32-byte format."""
    raw = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


def serialize_private_key_pem(private_key: Ed25519PrivateKey) -> str:
    """Serialize an Ed25519 private key to unencrypted PKCS8 PEM (for dev/test isolation only)."""
    pem_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return pem_bytes.decode("utf-8")


def load_public_key(key_material: str) -> Ed25519PublicKey:
    """Load an Ed25519 public key from PEM or base64-encoded raw 32-byte material."""
    cleaned = key_material.strip()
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
    cleaned = pem_material.strip()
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
    """Public-only trust store used exclusively for verifying signatures.

    This store never holds private keys and can safely be used by public endpoints.
    """

    def __init__(self) -> None:
        self._keys: Dict[str, Tuple[Ed25519PublicKey, PublicKeyMetadata]] = {}

    def register_key(
        self,
        key_id: str,
        public_key: Ed25519PublicKey,
        *,
        active: bool = True,
        description: str = "",
        created_at: Optional[datetime] = None,
    ) -> PublicKeyMetadata:
        """Register a trusted Ed25519 public key under `key_id`."""
        normalized_id = key_id.strip()
        if not normalized_id:
            raise KeyManagementError("public_key_id cannot be empty.")

        meta = PublicKeyMetadata(
            key_id=normalized_id,
            algorithm="Ed25519",
            public_key_b64=serialize_public_key_b64(public_key),
            public_key_pem=serialize_public_key_pem(public_key),
            active=active,
            description=description,
            created_at=created_at or datetime.now(timezone.utc),
        )
        self._keys[normalized_id] = (public_key, meta)
        return meta

    def register_key_material(
        self,
        key_id: str,
        key_material: str,
        *,
        active: bool = True,
        description: str = "",
    ) -> PublicKeyMetadata:
        """Parse and register a trusted public key from PEM or base64 material."""
        public_key = load_public_key(key_material)
        return self.register_key(
            key_id=key_id,
            public_key=public_key,
            active=active,
            description=description,
        )

    def get_public_key(self, key_id: str) -> Ed25519PublicKey:
        """Retrieve a trusted Ed25519 public key by its identifier."""
        entry = self._keys.get(key_id)
        if entry is None:
            raise KeyManagementError(f"Unknown or untrusted public_key_id: {key_id}")
        public_key, meta = entry
        if not meta.active:
            raise KeyManagementError(f"Public key {key_id} is inactive/retired.")
        return public_key

    def has_key(self, key_id: str) -> bool:
        """Check whether an active trusted public key exists for `key_id`."""
        entry = self._keys.get(key_id)
        return entry is not None and entry[1].active

    def list_metadata(self) -> List[PublicKeyMetadata]:
        """Return public metadata for all registered keys."""
        return [meta for _, meta in self._keys.values()]

    @classmethod
    def from_json(cls, raw_json: str) -> "VerifierKeyStore":
        """Build a VerifierKeyStore from a JSON dict mapping key_id -> key_material."""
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
    """Abstract interface for signing operations (KMS, HSM, Vault, or isolated local key).

    Verification services must NOT depend on this interface.
    """

    @property
    @abstractmethod
    def key_id(self) -> str:
        """Identifier of the active signing key (matches public_key_id in VerifierKeyStore)."""

    @abstractmethod
    def sign(self, payload: bytes) -> bytes:
        """Produce raw Ed25519 signature bytes over `payload`."""

    @abstractmethod
    def public_key(self) -> Ed25519PublicKey:
        """Return the corresponding Ed25519 public key for registration in VerifierKeyStore."""


class LocalEd25519SigningProvider(SigningKeyProvider):
    """Isolated local Ed25519 signing provider for development, tests, or file/env-injected secrets.

    Never expose this provider or its private key to frontend, DB, or public verification routes.
    """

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
    def generate_ephemeral(cls, key_id: str = "lina-dev-ephemeral-1") -> "LocalEd25519SigningProvider":
        """Create an isolated in-memory keypair for development or automated tests."""
        private_key, _ = generate_ed25519_keypair()
        return cls(key_id=key_id, private_key=private_key)

    @classmethod
    def from_pem(cls, key_id: str, pem_material: str) -> "LocalEd25519SigningProvider":
        """Load signing provider from PKCS8 PEM string (e.g. injected via secret env)."""
        # Support literal \n sequences commonly used in .env files
        normalized_pem = pem_material.replace("\\n", "\n")
        return cls(key_id=key_id, private_key=load_private_key_pem(normalized_pem))

    @classmethod
    def from_pem_file(cls, key_id: str, pem_path: str | Path) -> "LocalEd25519SigningProvider":
        """Load signing provider from a protected filesystem path outside the repository."""
        path = Path(pem_path)
        if not path.is_file():
            raise KeyManagementError(f"Signing private key file not found: {path}")
        return cls.from_pem(key_id=key_id, pem_material=path.read_text(encoding="utf-8"))


class SecretManagerSigningProvider(SigningKeyProvider, ABC):
    """Extension point for external Secret Managers / KMS / HSM (AWS KMS, GCP KMS, Vault).

    Implement `sign(payload)` using the remote KMS/HSM asymmetric signing API so that
    private key material never enters application memory.
    """
