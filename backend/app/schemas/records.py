"""Official records and LINA Verify request/response schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

RecordType = Literal["link", "domain", "message_code", "wallet"]
RecordStatus = Literal["active", "revoked"]
VerificationStatus = Literal["official", "unrecognized"]
VerificationReasonCode = Literal[
    "verified_official",
    "not_found",
    "revoked",
    "expired",
    "signature_invalid",
]


class SignatureMetadataResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    record_version: int
    algorithm: str
    signature: str
    public_key_id: str
    payload_hash: str
    signed_at: datetime


class OfficialRecordCreate(BaseModel):
    record_type: RecordType
    value: str = Field(min_length=1, max_length=2048)
    description: str = Field(min_length=3, max_length=1000)
    expires_at: datetime | None = None

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("A descrição deve ter ao menos 3 caracteres.")
        return cleaned

    @field_validator("expires_at")
    @classmethod
    def validate_expires_at(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        utc_value = (
            value.replace(tzinfo=timezone.utc)
            if value.tzinfo is None
            else value.astimezone(timezone.utc)
        )
        if utc_value <= datetime.now(timezone.utc):
            raise ValueError("A data de expiração deve estar no futuro.")
        return utc_value


class OfficialRecordRevoke(BaseModel):
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("O motivo da revogação deve ter ao menos 3 caracteres.")
        return cleaned


class OfficialRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    record_type: RecordType
    value: str
    normalized_value: str
    description: str
    status: RecordStatus
    version: int
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None
    revocation_reason: str | None
    latest_signature: SignatureMetadataResponse | None = None


class OfficialRecordListResponse(BaseModel):
    items: list[OfficialRecordResponse]
    total: int
    limit: int
    offset: int


class VerifyRequest(BaseModel):
    record_type: RecordType
    value: str = Field(min_length=1, max_length=2048)


class VerifyRecordSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    record_type: RecordType
    value: str
    normalized_value: str
    description: str
    status: RecordStatus
    version: int
    created_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None


class VerifySignatureSummary(BaseModel):
    verified: bool
    algorithm: str | None = None
    public_key_id: str | None = None
    signed_at: datetime | None = None
    payload_hash: str | None = None


class VerifyResponse(BaseModel):
    status: VerificationStatus
    label: str
    reason_code: VerificationReasonCode
    message: str
    disclaimer: str
    normalized_value: str
    checked_at: datetime
    record: VerifyRecordSummary | None = None
    signature: VerifySignatureSummary | None = None
