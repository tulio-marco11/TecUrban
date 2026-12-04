"""Pydantic schemas for official records, digital signatures, and public verification."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.normalization import NormalizationError, RecordType, normalize_record_value


class RecordStatus(str, Enum):
    """Lifecycle status of an official record."""

    ACTIVE = "active"
    REVOKED = "revoked"


class VerificationClassification(str, Enum):
    """Public-facing classification presented to investors."""

    OFICIAL = "OFICIAL"
    NAO_RECONHECIDO = "NÃO RECONHECIDO"


class VerificationReason(str, Enum):
    """Internal differentiated classification reason (never auto-labels unknown as fraud)."""

    VERIFIED_OFFICIAL = "verified_official"
    RECORD_NOT_FOUND = "record_not_found"
    INVALID_SIGNATURE = "invalid_signature"
    MISSING_SIGNATURE = "missing_signature"
    UNTRUSTED_PUBLIC_KEY = "untrusted_public_key"
    MALFORMED_RECORD_DATA = "malformed_record_data"
    RECORD_REVOKED = "record_revoked"
    RECORD_EXPIRED = "record_expired"


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class OfficialRecordCreate(BaseModel):
    """Input schema to register and digitally sign a new official record."""

    record_type: RecordType
    value: str = Field(..., min_length=1, max_length=2048)
    description: str = Field(..., min_length=3, max_length=500)
    expires_at: Optional[datetime] = None

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Description must have at least 3 non-whitespace characters.")
        return cleaned

    @field_validator("expires_at")
    @classmethod
    def normalize_expires_at(cls, v: Optional[datetime]) -> Optional[datetime]:
        return _ensure_utc(v) if v is not None else None

    @model_validator(mode="after")
    def validate_and_normalize_value(self) -> "OfficialRecordCreate":
        try:
            self.value = normalize_record_value(self.record_type, self.value)
        except NormalizationError as exc:
            raise ValueError(str(exc)) from exc
        return self


class OfficialRecordRevokeRequest(BaseModel):
    """Input schema to revoke an existing official record with a newly signed version."""

    reason: Optional[str] = Field(default=None, max_length=300)


class SignableRecordData(BaseModel):
    """Complete canonical dataset protected by the Ed25519 digital signature."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    record_type: RecordType
    value: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    status: RecordStatus
    created_at: datetime
    expires_at: Optional[datetime] = None
    version: int = Field(..., ge=1)

    @field_validator("created_at")
    @classmethod
    def normalize_created_at(cls, v: datetime) -> datetime:
        return _ensure_utc(v)

    @field_validator("expires_at")
    @classmethod
    def normalize_expires_at(cls, v: Optional[datetime]) -> Optional[datetime]:
        return _ensure_utc(v) if v is not None else None


class DigitalSignatureOut(BaseModel):
    """Public metadata for a record's Ed25519 signature."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    record_id: str
    record_version: int
    signature_format_version: str
    algorithm: str
    signature: str
    public_key_id: str
    signed_at: datetime


class OfficialRecordOut(BaseModel):
    """Official record representation including its latest signature metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    record_type: RecordType
    value: str
    description: str
    status: RecordStatus
    version: int
    created_at: datetime
    expires_at: Optional[datetime] = None
    signature: Optional[DigitalSignatureOut] = None


class VerificationRequest(BaseModel):
    """Public request payload to verify a link, domain, message_code, or wallet."""

    record_type: RecordType
    value: str = Field(..., min_length=1, max_length=2048)

    @model_validator(mode="after")
    def validate_and_normalize(self) -> "VerificationRequest":
        try:
            self.value = normalize_record_value(self.record_type, self.value)
        except NormalizationError as exc:
            raise ValueError(str(exc)) from exc
        return self


class PublicRecordSummary(BaseModel):
    """Verified official record details safe to return to the public investor UI."""

    id: str
    record_type: RecordType
    value: str
    description: str
    status: RecordStatus
    version: int
    created_at: datetime
    expires_at: Optional[datetime] = None
    public_key_id: str
    signature_format_version: str
    algorithm: str
    signed_at: datetime


class VerificationInternalResult(BaseModel):
    """Full internal verification outcome used by backend services, auditing, and tests."""

    classification: VerificationClassification
    is_official: bool
    reason: VerificationReason
    public_status_code: str
    public_message: str
    checked_at: datetime
    record_type: RecordType
    normalized_value: str
    record: Optional[PublicRecordSummary] = None


class VerificationPublicResponse(BaseModel):
    """Public HTTP response returned by LINA Verify endpoints."""

    classification: VerificationClassification
    is_official: bool
    status_code: str
    message: str
    checked_at: datetime
    record_type: RecordType
    normalized_value: str
    record: Optional[PublicRecordSummary] = None


class PublicKeyInfoOut(BaseModel):
    """Public key metadata exposed so external verifiers can audit signatures."""

    key_id: str
    algorithm: str
    public_key_b64: str
    public_key_pem: str
    active: bool
    description: str = ""
    created_at: Optional[datetime] = None
