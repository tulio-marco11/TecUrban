"""FastAPI routes for public record verification and signed record administration.

Note for Backend / Auth integration:
- Public routes (`/api/v1/verify*`, `/api/v1/keys/public`) never touch private keys.
- Administrative routes (`/api/v1/records*`) should be gated by the authentication
  and RBAC dependency provided by the backend/auth module before production deployment.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.keys import (
    KeyManagementError,
    LocalEd25519SigningProvider,
    SigningKeyProvider,
    VerifierKeyStore,
)
from app.database.connection import get_db
from app.schemas.records import (
    DigitalSignatureOut,
    OfficialRecordCreate,
    OfficialRecordOut,
    OfficialRecordRevokeRequest,
    PublicKeyInfoOut,
    RecordStatus,
    VerificationPublicResponse,
    VerificationRequest,
)
from app.services.normalization import NormalizationError, RecordType
from app.services.signature import SignatureService, SigningNotConfiguredError
from app.services.verification import (
    DuplicateRecordError,
    OfficialRecordRegistryService,
    RecordNotFoundError,
    VerificationService,
    to_public_response,
)

router = APIRouter(prefix="/api/v1", tags=["Verification & Cryptography"])


@lru_cache(maxsize=1)
def _get_ephemeral_dev_signer(key_id: str) -> LocalEd25519SigningProvider:
    """Isolated ephemeral dev signer used only when LINA_ALLOW_EPHEMERAL_DEV_KEYS=true."""
    return LocalEd25519SigningProvider.generate_ephemeral(key_id=key_id)


def get_signing_provider(
    settings: Settings = Depends(get_settings),
) -> Optional[SigningKeyProvider]:
    """Resolve the isolated SigningKeyProvider from secure environment configuration."""
    if settings.signing_private_key_pem:
        return LocalEd25519SigningProvider.from_pem(
            key_id=settings.signing_key_id,
            pem_material=settings.signing_private_key_pem,
        )
    if settings.signing_private_key_path:
        return LocalEd25519SigningProvider.from_pem_file(
            key_id=settings.signing_key_id,
            pem_path=settings.signing_private_key_path,
        )
    if settings.allow_ephemeral_dev_keys and settings.environment != "production":
        return _get_ephemeral_dev_signer(settings.signing_key_id)
    return None


def get_verifier_key_store(
    settings: Settings = Depends(get_settings),
) -> VerifierKeyStore:
    """Build the public-only VerifierKeyStore from trusted configuration."""
    store = VerifierKeyStore.from_json(settings.trusted_public_keys_json)
    if settings.allow_ephemeral_dev_keys and settings.environment != "production":
        dev_signer = _get_ephemeral_dev_signer(settings.signing_key_id)
        if not store.has_key(dev_signer.key_id):
            store.register_key(
                key_id=dev_signer.key_id,
                public_key=dev_signer.public_key(),
                description="Ephemeral development verification key (non-production)",
            )
    return store


def get_verification_service(
    key_store: VerifierKeyStore = Depends(get_verifier_key_store),
) -> VerificationService:
    """Public verification dependency — holds ONLY public keys, never private keys."""
    return VerificationService(
        signature_service=SignatureService(key_store=key_store, signing_provider=None)
    )


def get_registry_service(
    key_store: VerifierKeyStore = Depends(get_verifier_key_store),
    signing_provider: Optional[SigningKeyProvider] = Depends(get_signing_provider),
) -> OfficialRecordRegistryService:
    """Administrative registry dependency for signing and revoking records."""
    if signing_provider is not None and not key_store.has_key(signing_provider.key_id):
        key_store.register_key(
            key_id=signing_provider.key_id,
            public_key=signing_provider.public_key(),
        )
    return OfficialRecordRegistryService(
        signature_service=SignatureService(
            key_store=key_store,
            signing_provider=signing_provider,
        )
    )


@router.post(
    "/verify",
    response_model=VerificationPublicResponse,
    summary="Verify whether a link, domain, message code, or wallet is official",
)
def verify_official_record(
    payload: VerificationRequest,
    db: Session = Depends(get_db),
    service: VerificationService = Depends(get_verification_service),
) -> VerificationPublicResponse:
    result = service.verify_by_value(
        db,
        record_type=payload.record_type,
        value=payload.value,
    )
    return to_public_response(result)


@router.get(
    "/verify",
    response_model=VerificationPublicResponse,
    summary="Verify an official record via query parameters",
)
def verify_official_record_query(
    record_type: RecordType = Query(...),
    value: str = Query(..., min_length=1, max_length=2048),
    db: Session = Depends(get_db),
    service: VerificationService = Depends(get_verification_service),
) -> VerificationPublicResponse:
    try:
        result = service.verify_by_value(
            db,
            record_type=record_type,
            value=value,
        )
    except NormalizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    return to_public_response(result)


@router.get(
    "/verify/{record_id}",
    response_model=VerificationPublicResponse,
    summary="Verify an official record by its UUID",
)
def verify_official_record_by_id(
    record_id: str,
    db: Session = Depends(get_db),
    service: VerificationService = Depends(get_verification_service),
) -> VerificationPublicResponse:
    result = service.verify_by_id(db, record_id=record_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Official record not found.",
        )
    return to_public_response(result)


@router.get(
    "/keys/public",
    response_model=list[PublicKeyInfoOut],
    summary="List trusted public keys used to verify LINA signatures",
)
def list_trusted_public_keys(
    key_store: VerifierKeyStore = Depends(get_verifier_key_store),
) -> list[PublicKeyInfoOut]:
    return [
        PublicKeyInfoOut(
            key_id=meta.key_id,
            algorithm=meta.algorithm,
            public_key_b64=meta.public_key_b64,
            public_key_pem=meta.public_key_pem,
            active=meta.active,
            description=meta.description,
            created_at=meta.created_at,
        )
        for meta in key_store.list_metadata()
    ]


@router.post(
    "/records",
    response_model=OfficialRecordOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register and digitally sign an official record (Admin)",
)
def create_official_record(
    payload: OfficialRecordCreate,
    db: Session = Depends(get_db),
    registry: OfficialRecordRegistryService = Depends(get_registry_service),
) -> OfficialRecordOut:
    try:
        record = registry.register_record(db, payload)
    except DuplicateRecordError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except (SigningNotConfiguredError, KeyManagementError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    latest_sig = record.signatures[0] if record.signatures else None
    return OfficialRecordOut(
        id=record.id,
        record_type=RecordType(record.record_type),
        value=record.value,
        description=record.description,
        status=RecordStatus(record.status),
        version=record.version,
        created_at=record.created_at,
        expires_at=record.expires_at,
        signature=DigitalSignatureOut.model_validate(latest_sig) if latest_sig else None,
    )


@router.post(
    "/records/{record_id}/revoke",
    response_model=OfficialRecordOut,
    summary="Revoke an official record and re-sign the revoked state (Admin)",
)
def revoke_official_record(
    record_id: str,
    _: Optional[OfficialRecordRevokeRequest] = None,
    db: Session = Depends(get_db),
    registry: OfficialRecordRegistryService = Depends(get_registry_service),
) -> OfficialRecordOut:
    try:
        record = registry.revoke_record(db, record_id=record_id)
    except RecordNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except (SigningNotConfiguredError, KeyManagementError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    latest_sig = record.signatures[0] if record.signatures else None
    return OfficialRecordOut(
        id=record.id,
        record_type=RecordType(record.record_type),
        value=record.value,
        description=record.description,
        status=RecordStatus(record.status),
        version=record.version,
        created_at=record.created_at,
        expires_at=record.expires_at,
        signature=DigitalSignatureOut.model_validate(latest_sig) if latest_sig else None,
    )
