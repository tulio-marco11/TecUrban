"""Ed25519 digital signature and canonical serialization service for LINA.

Security guarantees:
- Canonical serialization (`lina-record-v1`) covers all integrity-critical fields:
  format_version, id, record_type, value, description, status, created_at,
  expires_at, version, and public_key_id.
- Any modification to value, status, expiration, identifier, version, description,
  or public_key_id invalidates the signature unless re-signed with a valid key.
- Domain-separated UTF-8 JSON bytes prevent cross-protocol signature replay.
- Signing keys are strictly separated from verification-only public key stores.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping, Optional
from uuid import UUID

from cryptography.exceptions import InvalidSignature

from app.core.keys import KeyManagementError, SigningKeyProvider, VerifierKeyStore
from app.schemas.records import RecordStatus, SignableRecordData, VerificationReason
from app.services.normalization import NormalizationError, RecordType, normalize_record_value

CANONICAL_FORMAT_VERSION = "lina-record-v1"
SIGNATURE_DOMAIN_PREFIX = b"LINA-OFFICIAL-RECORD-V1\n"
SIGNATURE_ALGORITHM = "Ed25519"
ED25519_SIGNATURE_BYTES = 64


class SignatureError(Exception):
    """Base error for canonical serialization or signing operations."""


class SigningNotConfiguredError(SignatureError):
    """Raised when signing is attempted without a configured SigningKeyProvider."""


class CanonicalSerializationError(SignatureError):
    """Raised when required fields are missing or invalid for canonical signing."""


@dataclass(frozen=True)
class GeneratedSignature:
    """Result of signing a canonical LINA official record."""

    signature_b64: str
    public_key_id: str
    format_version: str
    algorithm: str
    signed_at: datetime
    canonical_json: str


@dataclass(frozen=True)
class SignatureVerificationOutcome:
    """Result of verifying an Ed25519 signature over a record."""

    valid: bool
    reason: VerificationReason
    detail: str


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_canonical_timestamp(dt: datetime) -> str:
    """Format a datetime deterministically as UTC ISO-8601 with microseconds and Z suffix."""
    if not isinstance(dt, datetime):
        raise CanonicalSerializationError("Timestamp field must be a datetime instance.")
    return _ensure_utc(dt).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _extract_field(source: Any, field_name: str) -> Any:
    if isinstance(source, Mapping):
        if field_name not in source:
            raise CanonicalSerializationError(f"Missing required field: {field_name}")
        return source[field_name]
    if not hasattr(source, field_name):
        raise CanonicalSerializationError(f"Missing required field: {field_name}")
    return getattr(source, field_name)


def build_canonical_payload_dict(
    record: SignableRecordData | Any,
    *,
    public_key_id: str,
    format_version: str = CANONICAL_FORMAT_VERSION,
) -> dict[str, Any]:
    """Validate and build the deterministic dictionary signed by Ed25519."""
    if format_version != CANONICAL_FORMAT_VERSION:
        raise CanonicalSerializationError(
            f"Unsupported signature_format_version: {format_version!r}"
        )

    cleaned_key_id = (public_key_id or "").strip()
    if not cleaned_key_id:
        raise CanonicalSerializationError("Missing required field: public_key_id")

    raw_id = _extract_field(record, "id")
    if raw_id is None or str(raw_id).strip() == "":
        raise CanonicalSerializationError("Missing required field: id")
    try:
        canonical_id = str(UUID(str(raw_id)))
    except ValueError as exc:
        raise CanonicalSerializationError("Invalid UUID for record id.") from exc

    raw_type = _extract_field(record, "record_type")
    try:
        resolved_type = (
            raw_type if isinstance(raw_type, RecordType) else RecordType(str(raw_type))
        )
    except ValueError as exc:
        raise CanonicalSerializationError(f"Invalid record_type: {raw_type!r}") from exc

    raw_value = _extract_field(record, "value")
    if raw_value is None or not isinstance(raw_value, str) or not raw_value.strip():
        raise CanonicalSerializationError("Missing required field: value")
    try:
        canonical_value = normalize_record_value(resolved_type, raw_value)
    except NormalizationError as exc:
        raise CanonicalSerializationError(f"Invalid value for {resolved_type.value}: {exc}") from exc

    raw_description = _extract_field(record, "description")
    if not isinstance(raw_description, str) or not raw_description.strip():
        raise CanonicalSerializationError("Missing required field: description")
    canonical_description = raw_description.strip()

    raw_status = _extract_field(record, "status")
    try:
        resolved_status = (
            raw_status if isinstance(raw_status, RecordStatus) else RecordStatus(str(raw_status))
        )
    except ValueError as exc:
        raise CanonicalSerializationError(f"Invalid status: {raw_status!r}") from exc

    raw_created_at = _extract_field(record, "created_at")
    if raw_created_at is None:
        raise CanonicalSerializationError("Missing required field: created_at")
    if isinstance(raw_created_at, str):
        try:
            raw_created_at = datetime.fromisoformat(raw_created_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise CanonicalSerializationError("Invalid created_at ISO timestamp.") from exc
    canonical_created_at = format_canonical_timestamp(raw_created_at)

    # expires_at may be None, but the field itself must exist on the record object/mapping
    raw_expires_at = _extract_field(record, "expires_at")
    if raw_expires_at is None:
        canonical_expires_at: Optional[str] = None
    else:
        if isinstance(raw_expires_at, str):
            try:
                raw_expires_at = datetime.fromisoformat(raw_expires_at.replace("Z", "+00:00"))
            except ValueError as exc:
                raise CanonicalSerializationError("Invalid expires_at ISO timestamp.") from exc
        canonical_expires_at = format_canonical_timestamp(raw_expires_at)

    raw_version = _extract_field(record, "version")
    if isinstance(raw_version, bool) or not isinstance(raw_version, int) or raw_version < 1:
        raise CanonicalSerializationError("Field 'version' must be an integer >= 1.")

    return {
        "format_version": format_version,
        "id": canonical_id,
        "record_type": resolved_type.value,
        "value": canonical_value,
        "description": canonical_description,
        "status": resolved_status.value,
        "created_at": canonical_created_at,
        "expires_at": canonical_expires_at,
        "version": raw_version,
        "public_key_id": cleaned_key_id,
    }


def serialize_canonical_json(payload_dict: dict[str, Any]) -> str:
    """Serialize payload dictionary to deterministic compact UTF-8 JSON."""
    return json.dumps(
        payload_dict,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def serialize_signing_bytes(
    record: SignableRecordData | Any,
    *,
    public_key_id: str,
    format_version: str = CANONICAL_FORMAT_VERSION,
) -> tuple[bytes, str]:
    """Return domain-separated signing bytes and the canonical JSON string."""
    payload_dict = build_canonical_payload_dict(
        record,
        public_key_id=public_key_id,
        format_version=format_version,
    )
    canonical_json = serialize_canonical_json(payload_dict)
    signing_bytes = SIGNATURE_DOMAIN_PREFIX + canonical_json.encode("utf-8")
    return signing_bytes, canonical_json


class SignatureService:
    """Produces and verifies Ed25519 digital signatures for LINA official records."""

    def __init__(
        self,
        key_store: VerifierKeyStore,
        signing_provider: Optional[SigningKeyProvider] = None,
    ) -> None:
        self._key_store = key_store
        self._signing_provider = signing_provider

    @property
    def key_store(self) -> VerifierKeyStore:
        """Public-only verification key store."""
        return self._key_store

    def sign_record(
        self,
        record: SignableRecordData | Any,
        *,
        format_version: str = CANONICAL_FORMAT_VERSION,
    ) -> GeneratedSignature:
        """Canonically serialize `record` and sign it with the configured SigningKeyProvider."""
        if self._signing_provider is None:
            raise SigningNotConfiguredError(
                "No SigningKeyProvider configured. Verification-only instances cannot sign."
            )

        public_key_id = self._signing_provider.key_id
        signing_bytes, canonical_json = serialize_signing_bytes(
            record,
            public_key_id=public_key_id,
            format_version=format_version,
        )
        raw_signature = self._signing_provider.sign(signing_bytes)
        if len(raw_signature) != ED25519_SIGNATURE_BYTES:
            raise SignatureError("Signing provider returned an invalid Ed25519 signature length.")

        return GeneratedSignature(
            signature_b64=base64.b64encode(raw_signature).decode("ascii"),
            public_key_id=public_key_id,
            format_version=format_version,
            algorithm=SIGNATURE_ALGORITHM,
            signed_at=datetime.now(timezone.utc),
            canonical_json=canonical_json,
        )

    def verify_record_signature(
        self,
        record: SignableRecordData | Any,
        *,
        signature_b64: str,
        public_key_id: str,
        format_version: str = CANONICAL_FORMAT_VERSION,
        algorithm: str = SIGNATURE_ALGORITHM,
    ) -> SignatureVerificationOutcome:
        """Verify an Ed25519 signature against the trusted public key store."""
        if algorithm != SIGNATURE_ALGORITHM:
            return SignatureVerificationOutcome(
                valid=False,
                reason=VerificationReason.INVALID_SIGNATURE,
                detail=f"Unsupported signature algorithm: {algorithm!r}",
            )

        if not signature_b64 or not isinstance(signature_b64, str):
            return SignatureVerificationOutcome(
                valid=False,
                reason=VerificationReason.MISSING_SIGNATURE,
                detail="Digital signature string is missing.",
            )

        try:
            raw_sig = base64.b64decode(signature_b64.strip(), validate=True)
        except Exception:
            return SignatureVerificationOutcome(
                valid=False,
                reason=VerificationReason.INVALID_SIGNATURE,
                detail="Signature is not valid base64.",
            )

        if len(raw_sig) != ED25519_SIGNATURE_BYTES:
            return SignatureVerificationOutcome(
                valid=False,
                reason=VerificationReason.INVALID_SIGNATURE,
                detail="Signature byte length does not match Ed25519 (64 bytes).",
            )

        try:
            public_key = self._key_store.get_public_key(public_key_id)
        except KeyManagementError as exc:
            return SignatureVerificationOutcome(
                valid=False,
                reason=VerificationReason.UNTRUSTED_PUBLIC_KEY,
                detail=str(exc),
            )

        try:
            signing_bytes, _ = serialize_signing_bytes(
                record,
                public_key_id=public_key_id,
                format_version=format_version,
            )
        except CanonicalSerializationError as exc:
            return SignatureVerificationOutcome(
                valid=False,
                reason=VerificationReason.MALFORMED_RECORD_DATA,
                detail=str(exc),
            )

        try:
            public_key.verify(raw_sig, signing_bytes)
        except InvalidSignature:
            return SignatureVerificationOutcome(
                valid=False,
                reason=VerificationReason.INVALID_SIGNATURE,
                detail="Ed25519 signature verification failed (altered signature or tampered data).",
            )

        return SignatureVerificationOutcome(
            valid=True,
            reason=VerificationReason.VERIFIED_OFFICIAL,
            detail="Ed25519 signature verified against trusted public key.",
        )
