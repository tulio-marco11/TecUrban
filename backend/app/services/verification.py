"""Public verification and official record registry services for LINA.

Security separation:
- `VerificationService` requires ONLY a verification-only `SignatureService`
  (public keys only, no private signing key).
- `OfficialRecordRegistryService` handles administrative creation, signing, and
  signed revocation of official records using a `SigningKeyProvider`.
- Unknown or unverifiable records are NEVER automatically classified as fraud.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.models import DigitalSignatureModel, OfficialRecordModel
from app.schemas.records import (
    OfficialRecordCreate,
    PublicRecordSummary,
    RecordStatus,
    VerificationClassification,
    VerificationInternalResult,
    VerificationPublicResponse,
    VerificationReason,
)
from app.services.normalization import RecordType, normalize_record_value
from app.services.signature import SignatureService


class RecordRegistryError(Exception):
    """Base exception for record registration and lifecycle errors."""


class DuplicateRecordError(RecordRegistryError):
    """Raised when attempting to register an already existing (record_type, value)."""


class RecordNotFoundError(RecordRegistryError):
    """Raised when an official record UUID cannot be found."""


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


_PUBLIC_MESSAGES: dict[VerificationReason, tuple[str, str]] = {
    VerificationReason.VERIFIED_OFFICIAL: (
        "official",
        "Registro oficial verificado: ativo, dentro da validade e com assinatura digital válida.",
    ),
    VerificationReason.RECORD_NOT_FOUND: (
        "not_found",
        (
            "Não foi possível confirmar este registro na base oficial da LINA. "
            "Isso não indica automaticamente fraude, pois um registro legítimo pode ainda "
            "não estar cadastrado. Confirme por canais oficiais antes de prosseguir."
        ),
    ),
    VerificationReason.RECORD_REVOKED: (
        "revoked",
        (
            "Este registro foi oficialmente revogado pela organização emissora e não "
            "deve mais ser considerado ativo."
        ),
    ),
    VerificationReason.RECORD_EXPIRED: (
        "expired",
        (
            "Este registro oficial ultrapassou sua data de validade e não está mais "
            "ativo para verificação."
        ),
    ),
    VerificationReason.INVALID_SIGNATURE: (
        "unverified",
        (
            "Não foi possível confirmar a autenticidade criptográfica deste registro. "
            "Não utilize este dado como oficial sem confirmação adicional."
        ),
    ),
    VerificationReason.MISSING_SIGNATURE: (
        "unverified",
        (
            "O registro não possui uma assinatura digital válida correspondente à versão atual. "
            "Não foi possível confirmar sua autenticidade."
        ),
    ),
    VerificationReason.UNTRUSTED_PUBLIC_KEY: (
        "unverified",
        (
            "A chave pública associada à assinatura deste registro não é confiável ou está inativa. "
            "Não foi possível confirmar sua autenticidade."
        ),
    ),
    VerificationReason.MALFORMED_RECORD_DATA: (
        "unverified",
        (
            "Os dados do registro apresentaram inconsistência estrutural durante a verificação "
            "e não puderam ser autenticados."
        ),
    ),
}


def to_public_response(result: VerificationInternalResult) -> VerificationPublicResponse:
    """Map an internal verification result to a safe public API response."""
    return VerificationPublicResponse(
        classification=result.classification,
        is_official=result.is_official,
        status_code=result.public_status_code,
        message=result.public_message,
        checked_at=result.checked_at,
        record_type=result.record_type,
        normalized_value=result.normalized_value,
        record=result.record,
    )


class VerificationService:
    """Verifies official records using only trusted public keys."""

    def __init__(self, signature_service: SignatureService) -> None:
        self._signature_service = signature_service

    def verify_by_value(
        self,
        db: Session,
        *,
        record_type: RecordType | str,
        value: str,
        now: Optional[datetime] = None,
    ) -> VerificationInternalResult:
        """Normalize input, look up the record, verify signature, status, and expiration."""
        resolved_type = (
            record_type if isinstance(record_type, RecordType) else RecordType(record_type)
        )
        normalized_value = normalize_record_value(resolved_type, value)
        checked_at = _ensure_utc(now or datetime.now(timezone.utc))

        stmt = (
            select(OfficialRecordModel)
            .options(selectinload(OfficialRecordModel.signatures))
            .where(
                OfficialRecordModel.record_type == resolved_type.value,
                OfficialRecordModel.value == normalized_value,
            )
        )
        record = db.execute(stmt).scalar_one_or_none()
        if record is None:
            status_code, message = _PUBLIC_MESSAGES[VerificationReason.RECORD_NOT_FOUND]
            return VerificationInternalResult(
                classification=VerificationClassification.NAO_RECONHECIDO,
                is_official=False,
                reason=VerificationReason.RECORD_NOT_FOUND,
                public_status_code=status_code,
                public_message=message,
                checked_at=checked_at,
                record_type=resolved_type,
                normalized_value=normalized_value,
                record=None,
            )

        return self._evaluate_record(record, checked_at=checked_at)

    def verify_by_id(
        self,
        db: Session,
        *,
        record_id: str,
        now: Optional[datetime] = None,
    ) -> Optional[VerificationInternalResult]:
        """Verify an official record by UUID, returning None if no row exists."""
        checked_at = _ensure_utc(now or datetime.now(timezone.utc))
        stmt = (
            select(OfficialRecordModel)
            .options(selectinload(OfficialRecordModel.signatures))
            .where(OfficialRecordModel.id == record_id)
        )
        record = db.execute(stmt).scalar_one_or_none()
        if record is None:
            return None
        return self._evaluate_record(record, checked_at=checked_at)

    def _evaluate_record(
        self,
        record: OfficialRecordModel,
        *,
        checked_at: datetime,
    ) -> VerificationInternalResult:
        resolved_type = RecordType(record.record_type)

        matching_signature: Optional[DigitalSignatureModel] = None
        for sig in record.signatures:
            if sig.record_version == record.version:
                matching_signature = sig
                break

        if matching_signature is None:
            status_code, message = _PUBLIC_MESSAGES[VerificationReason.MISSING_SIGNATURE]
            return VerificationInternalResult(
                classification=VerificationClassification.NAO_RECONHECIDO,
                is_official=False,
                reason=VerificationReason.MISSING_SIGNATURE,
                public_status_code=status_code,
                public_message=message,
                checked_at=checked_at,
                record_type=resolved_type,
                normalized_value=record.value,
                record=None,
            )

        sig_outcome = self._signature_service.verify_record_signature(
            record,
            signature_b64=matching_signature.signature,
            public_key_id=matching_signature.public_key_id,
            format_version=matching_signature.signature_format_version,
            algorithm=matching_signature.algorithm,
        )
        if not sig_outcome.valid:
            status_code, message = _PUBLIC_MESSAGES[sig_outcome.reason]
            return VerificationInternalResult(
                classification=VerificationClassification.NAO_RECONHECIDO,
                is_official=False,
                reason=sig_outcome.reason,
                public_status_code=status_code,
                public_message=message,
                checked_at=checked_at,
                record_type=resolved_type,
                normalized_value=record.value,
                record=None,
            )

        if record.status != RecordStatus.ACTIVE.value:
            status_code, message = _PUBLIC_MESSAGES[VerificationReason.RECORD_REVOKED]
            return VerificationInternalResult(
                classification=VerificationClassification.NAO_RECONHECIDO,
                is_official=False,
                reason=VerificationReason.RECORD_REVOKED,
                public_status_code=status_code,
                public_message=message,
                checked_at=checked_at,
                record_type=resolved_type,
                normalized_value=record.value,
                record=None,
            )

        if record.expires_at is not None and _ensure_utc(record.expires_at) <= checked_at:
            status_code, message = _PUBLIC_MESSAGES[VerificationReason.RECORD_EXPIRED]
            return VerificationInternalResult(
                classification=VerificationClassification.NAO_RECONHECIDO,
                is_official=False,
                reason=VerificationReason.RECORD_EXPIRED,
                public_status_code=status_code,
                public_message=message,
                checked_at=checked_at,
                record_type=resolved_type,
                normalized_value=record.value,
                record=None,
            )

        status_code, message = _PUBLIC_MESSAGES[VerificationReason.VERIFIED_OFFICIAL]
        summary = PublicRecordSummary(
            id=record.id,
            record_type=resolved_type,
            value=record.value,
            description=record.description,
            status=RecordStatus(record.status),
            version=record.version,
            created_at=_ensure_utc(record.created_at),
            expires_at=_ensure_utc(record.expires_at) if record.expires_at is not None else None,
            public_key_id=matching_signature.public_key_id,
            signature_format_version=matching_signature.signature_format_version,
            algorithm=matching_signature.algorithm,
            signed_at=_ensure_utc(matching_signature.signed_at),
        )
        return VerificationInternalResult(
            classification=VerificationClassification.OFICIAL,
            is_official=True,
            reason=VerificationReason.VERIFIED_OFFICIAL,
            public_status_code=status_code,
            public_message=message,
            checked_at=checked_at,
            record_type=resolved_type,
            normalized_value=record.value,
            record=summary,
        )


class OfficialRecordRegistryService:
    """Administrative service for registering, signing, and revoking official records."""

    def __init__(self, signature_service: SignatureService) -> None:
        self._signature_service = signature_service

    def register_record(
        self,
        db: Session,
        payload: OfficialRecordCreate,
        *,
        record_id: Optional[str] = None,
        created_at: Optional[datetime] = None,
    ) -> OfficialRecordModel:
        """Create a new official record, sign it with Ed25519, and persist both."""
        existing = db.execute(
            select(OfficialRecordModel).where(
                OfficialRecordModel.record_type == payload.record_type.value,
                OfficialRecordModel.value == payload.value,
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise DuplicateRecordError(
                f"Record already exists for ({payload.record_type.value}, {payload.value})."
            )

        now_utc = _ensure_utc(created_at or datetime.now(timezone.utc))
        record = OfficialRecordModel(
            id=record_id or str(uuid.uuid4()),
            record_type=payload.record_type.value,
            value=payload.value,
            description=payload.description,
            status=RecordStatus.ACTIVE.value,
            version=1,
            created_at=now_utc,
            expires_at=payload.expires_at,
        )

        generated = self._signature_service.sign_record(record)
        signature_row = DigitalSignatureModel(
            id=str(uuid.uuid4()),
            record_id=record.id,
            record_version=record.version,
            signature_format_version=generated.format_version,
            algorithm=generated.algorithm,
            signature=generated.signature_b64,
            public_key_id=generated.public_key_id,
            signed_at=generated.signed_at,
        )
        record.signatures.append(signature_row)

        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def revoke_record(
        self,
        db: Session,
        *,
        record_id: str,
    ) -> OfficialRecordModel:
        """Revoke a record, increment its version, and sign the revoked state."""
        stmt = (
            select(OfficialRecordModel)
            .options(selectinload(OfficialRecordModel.signatures))
            .where(OfficialRecordModel.id == record_id)
        )
        record = db.execute(stmt).scalar_one_or_none()
        if record is None:
            raise RecordNotFoundError(f"Official record {record_id} not found.")

        if record.status != RecordStatus.REVOKED.value:
            record.status = RecordStatus.REVOKED.value
            record.version += 1

            generated = self._signature_service.sign_record(record)
            signature_row = DigitalSignatureModel(
                id=str(uuid.uuid4()),
                record_id=record.id,
                record_version=record.version,
                signature_format_version=generated.format_version,
                algorithm=generated.algorithm,
                signature=generated.signature_b64,
                public_key_id=generated.public_key_id,
                signed_at=generated.signed_at,
            )
            record.signatures.append(signature_row)
            db.commit()
            db.refresh(record)

        return record
