"""Business logic for LINA Verify: registration, revocation, and public verification."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.database.models import DigitalSignature, OfficialRecord, User, utcnow
from app.schemas.records import (
    OfficialRecordCreate,
    OfficialRecordListResponse,
    OfficialRecordResponse,
    SignatureMetadataResponse,
    VerifyRecordSummary,
    VerifyRequest,
    VerifyResponse,
    VerifySignatureSummary,
)
from app.services.audit import record_audit_log
from app.services.normalization import normalize_record_value
from app.services.signature import SignatureService, build_canonical_payload

UNRECOGNIZED_DISCLAIMER = (
    "Um resultado 'Não reconhecido' não significa automaticamente fraude; "
    "pode se tratar de um registro legítimo ainda não cadastrado."
)
OFFICIAL_DISCLAIMER = (
    "Registro confirmado na base oficial da LINA com assinatura digital válida. "
    "Sempre confira o contexto completo da comunicação antes de realizar transações."
)


def _select_latest_signature(record: OfficialRecord) -> DigitalSignature | None:
    if not record.signatures:
        return None
    matching = [s for s in record.signatures if s.record_version == record.version]
    candidates = matching or record.signatures
    return max(candidates, key=lambda sig: sig.signed_at)


def serialize_official_record(record: OfficialRecord) -> OfficialRecordResponse:
    latest = _select_latest_signature(record)
    return OfficialRecordResponse(
        id=record.id,
        record_type=record.record_type,  # type: ignore[arg-type]
        value=record.value,
        normalized_value=record.normalized_value,
        description=record.description,
        status=record.status,  # type: ignore[arg-type]
        version=record.version,
        created_by=record.created_by,
        created_at=record.created_at,
        updated_at=record.updated_at,
        expires_at=record.expires_at,
        revoked_at=record.revoked_at,
        revocation_reason=record.revocation_reason,
        latest_signature=(
            SignatureMetadataResponse.model_validate(latest) if latest else None
        ),
    )


def create_official_record(
    db: Session,
    *,
    payload: OfficialRecordCreate,
    current_user: User,
    signature_service: SignatureService,
    ip_address: str | None = None,
) -> OfficialRecordResponse:
    """Create, canonically serialize, digitally sign, and persist a new official record."""
    normalized = normalize_record_value(payload.record_type, payload.value)

    existing = db.execute(
        select(OfficialRecord).where(
            OfficialRecord.record_type == payload.record_type,
            OfficialRecord.normalized_value == normalized,
            OfficialRecord.status == "active",
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(
            "Já existe um registro oficial ativo com este tipo e valor normalizado."
        )

    record_id = uuid.uuid4()
    now = utcnow()
    canonical = build_canonical_payload(
        record_id=record_id,
        record_type=payload.record_type,
        normalized_value=normalized,
        description=payload.description,
        status="active",
        version=1,
        created_at=now,
        expires_at=payload.expires_at,
        public_key_id=signature_service.active_public_key_id,
    )
    sig_result = signature_service.sign_payload(canonical)

    record = OfficialRecord(
        id=record_id,
        record_type=payload.record_type,
        value=payload.value.strip(),
        normalized_value=normalized,
        description=payload.description,
        status="active",
        version=1,
        canonical_payload=canonical,
        created_by=current_user.id,
        created_at=now,
        updated_at=now,
        expires_at=payload.expires_at,
    )
    signature = DigitalSignature(
        record_id=record_id,
        record_version=1,
        algorithm=sig_result.algorithm,
        signature=sig_result.signature,
        public_key_id=sig_result.public_key_id,
        payload_hash=sig_result.payload_hash,
        signed_at=now,
    )

    db.add(record)
    db.add(signature)
    record_audit_log(
        db,
        action="RECORD_CREATED",
        resource=f"official_records:{record_id}",
        user_id=current_user.id,
        details={
            "record_type": payload.record_type,
            "normalized_value": normalized,
            "public_key_id": sig_result.public_key_id,
            "version": 1,
        },
        ip_address=ip_address,
    )
    db.commit()

    refreshed = db.execute(
        select(OfficialRecord)
        .options(selectinload(OfficialRecord.signatures))
        .where(OfficialRecord.id == record_id)
    ).scalar_one()
    return serialize_official_record(refreshed)


def list_official_records(
    db: Session,
    *,
    record_type: str | None = None,
    record_status: str | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> OfficialRecordListResponse:
    """List official records with optional filters and pagination."""
    filters = []
    if record_type:
        filters.append(OfficialRecord.record_type == record_type)
    if record_status:
        filters.append(OfficialRecord.status == record_status)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            OfficialRecord.normalized_value.ilike(pattern)
            | OfficialRecord.description.ilike(pattern)
        )

    total = db.execute(
        select(func.count()).select_from(OfficialRecord).where(*filters)
    ).scalar_one()
    records = (
        db.execute(
            select(OfficialRecord)
            .options(selectinload(OfficialRecord.signatures))
            .where(*filters)
            .order_by(OfficialRecord.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return OfficialRecordListResponse(
        items=[serialize_official_record(r) for r in records],
        total=int(total),
        limit=limit,
        offset=offset,
    )


def get_official_record(db: Session, *, record_id: uuid.UUID) -> OfficialRecordResponse:
    """Fetch a single official record by ID."""
    record = db.execute(
        select(OfficialRecord)
        .options(selectinload(OfficialRecord.signatures))
        .where(OfficialRecord.id == record_id)
    ).scalar_one_or_none()
    if record is None:
        raise NotFoundError("Registro oficial não encontrado.")
    return serialize_official_record(record)


def revoke_official_record(
    db: Session,
    *,
    record_id: uuid.UUID,
    reason: str,
    current_user: User,
    signature_service: SignatureService,
    ip_address: str | None = None,
    commit: bool = True,
) -> OfficialRecordResponse:
    """Revoke an active official record and cryptographically sign the revocation version."""
    record = db.execute(
        select(OfficialRecord)
        .options(selectinload(OfficialRecord.signatures))
        .where(OfficialRecord.id == record_id)
    ).scalar_one_or_none()
    if record is None:
        raise NotFoundError("Registro oficial não encontrado.")
    if record.status == "revoked":
        raise ConflictError("Este registro oficial já foi revogado.")

    now = utcnow()
    record.status = "revoked"
    record.version += 1
    record.revoked_at = now
    record.revocation_reason = reason
    record.updated_at = now

    canonical = build_canonical_payload(
        record_id=record.id,
        record_type=record.record_type,
        normalized_value=record.normalized_value,
        description=record.description,
        status=record.status,
        version=record.version,
        created_at=record.created_at,
        expires_at=record.expires_at,
        public_key_id=signature_service.active_public_key_id,
    )
    record.canonical_payload = canonical
    sig_result = signature_service.sign_payload(canonical)

    signature = DigitalSignature(
        record_id=record.id,
        record_version=record.version,
        algorithm=sig_result.algorithm,
        signature=sig_result.signature,
        public_key_id=sig_result.public_key_id,
        payload_hash=sig_result.payload_hash,
        signed_at=now,
    )
    record.signatures.append(signature)
    db.add(signature)
    record_audit_log(
        db,
        action="RECORD_REVOKED",
        resource=f"official_records:{record.id}",
        user_id=current_user.id,
        details={
            "reason": reason,
            "version": record.version,
            "normalized_value": record.normalized_value,
        },
        ip_address=ip_address,
    )

    if commit:
        db.commit()
    else:
        db.flush()

    db.expire(record, ["signatures"])
    refreshed = db.execute(
        select(OfficialRecord)
        .options(selectinload(OfficialRecord.signatures))
        .where(OfficialRecord.id == record_id)
    ).scalar_one()
    return serialize_official_record(refreshed)


def verify_official_record(
    db: Session,
    *,
    payload: VerifyRequest,
    signature_service: SignatureService,
) -> VerifyResponse:
    """Public LINA Verify check: normalizes input, fetches record, checks validity and Ed25519 signature."""
    checked_at = datetime.now(timezone.utc)
    normalized = normalize_record_value(payload.record_type, payload.value)

    active_first = case((OfficialRecord.status == "active", 0), else_=1)
    record = (
        db.execute(
            select(OfficialRecord)
            .options(selectinload(OfficialRecord.signatures))
            .where(
                OfficialRecord.record_type == payload.record_type,
                OfficialRecord.normalized_value == normalized,
            )
            .order_by(active_first.asc(), OfficialRecord.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )

    if record is None:
        return VerifyResponse(
            status="unrecognized",
            label="Não reconhecido",
            reason_code="not_found",
            message=(
                "Não foi possível confirmar a autenticidade deste item na base oficial da LINA."
            ),
            disclaimer=UNRECOGNIZED_DISCLAIMER,
            normalized_value=normalized,
            checked_at=checked_at,
            record=None,
            signature=None,
        )

    record_summary = VerifyRecordSummary.model_validate(record)
    latest_sig = _select_latest_signature(record)

    if record.status == "revoked":
        return VerifyResponse(
            status="unrecognized",
            label="Não reconhecido",
            reason_code="revoked",
            message=(
                "Atenção: este registro constava na base oficial, mas foi revogado e não é mais válido."
            ),
            disclaimer=UNRECOGNIZED_DISCLAIMER,
            normalized_value=normalized,
            checked_at=checked_at,
            record=record_summary,
            signature=(
                VerifySignatureSummary(
                    verified=False,
                    algorithm=latest_sig.algorithm,
                    public_key_id=latest_sig.public_key_id,
                    signed_at=latest_sig.signed_at,
                    payload_hash=latest_sig.payload_hash,
                )
                if latest_sig
                else VerifySignatureSummary(verified=False)
            ),
        )

    if record.expires_at is not None:
        expires_utc = (
            record.expires_at.replace(tzinfo=timezone.utc)
            if record.expires_at.tzinfo is None
            else record.expires_at.astimezone(timezone.utc)
        )
        if expires_utc <= checked_at:
            return VerifyResponse(
                status="unrecognized",
                label="Não reconhecido",
                reason_code="expired",
                message="Este registro oficial expirou e não possui mais validade ativa.",
                disclaimer=UNRECOGNIZED_DISCLAIMER,
                normalized_value=normalized,
                checked_at=checked_at,
                record=record_summary,
                signature=(
                    VerifySignatureSummary(
                        verified=False,
                        algorithm=latest_sig.algorithm,
                        public_key_id=latest_sig.public_key_id,
                        signed_at=latest_sig.signed_at,
                        payload_hash=latest_sig.payload_hash,
                    )
                    if latest_sig
                    else VerifySignatureSummary(verified=False)
                ),
            )

    # Recompute canonical payload from live database fields (including description,
    # created_at, expires_at, and public_key_id) to detect any direct DB tampering.
    expected_canonical = build_canonical_payload(
        record_id=record.id,
        record_type=record.record_type,
        normalized_value=record.normalized_value,
        description=record.description,
        status=record.status,
        version=record.version,
        created_at=record.created_at,
        expires_at=record.expires_at,
        public_key_id=latest_sig.public_key_id if latest_sig is not None else "",
    )
    payload_intact = expected_canonical == record.canonical_payload

    signature_valid = False
    if payload_intact and latest_sig is not None and latest_sig.record_version == record.version:
        signature_valid = signature_service.verify_payload(
            canonical_payload=expected_canonical,
            signature_b64=latest_sig.signature,
            public_key_id=latest_sig.public_key_id,
            expected_payload_hash=latest_sig.payload_hash,
        )

    if signature_valid and latest_sig is not None:
        return VerifyResponse(
            status="official",
            label="Oficial",
            reason_code="verified_official",
            message="Registro oficial válido, ativo e com assinatura digital verificada.",
            disclaimer=OFFICIAL_DISCLAIMER,
            normalized_value=normalized,
            checked_at=checked_at,
            record=record_summary,
            signature=VerifySignatureSummary(
                verified=True,
                algorithm=latest_sig.algorithm,
                public_key_id=latest_sig.public_key_id,
                signed_at=latest_sig.signed_at,
                payload_hash=latest_sig.payload_hash,
            ),
        )

    return VerifyResponse(
        status="unrecognized",
        label="Não reconhecido",
        reason_code="signature_invalid",
        message=(
            "Não foi possível confirmar a integridade da assinatura digital deste registro."
        ),
        disclaimer=UNRECOGNIZED_DISCLAIMER,
        normalized_value=normalized,
        checked_at=checked_at,
        record=record_summary,
        signature=(
            VerifySignatureSummary(
                verified=False,
                algorithm=latest_sig.algorithm,
                public_key_id=latest_sig.public_key_id,
                signed_at=latest_sig.signed_at,
                payload_hash=latest_sig.payload_hash,
            )
            if latest_sig
            else VerifySignatureSummary(verified=False)
        ),
    )
