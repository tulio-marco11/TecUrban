"""LINA Verify public verification and administrative official records routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.rate_limit import get_client_ip, rate_limit_dependency
from app.core.security import require_roles
from app.database.connection import get_db
from app.database.models import User
from app.schemas.common import ErrorResponse
from app.schemas.records import (
    OfficialRecordCreate,
    OfficialRecordListResponse,
    OfficialRecordResponse,
    OfficialRecordRevoke,
    RecordStatus,
    RecordType,
    VerifyRequest,
    VerifyResponse,
)
from app.services import verification as verification_service
from app.services.signature import SignatureService, get_signature_service

router = APIRouter(prefix="/api/v1", tags=["LINA Verify"])

verify_rate_limit = rate_limit_dependency(
    bucket="public_verify",
    max_requests_attr="RATE_LIMIT_VERIFY_REQUESTS",
    window_seconds_attr="RATE_LIMIT_VERIFY_WINDOW_SECONDS",
)


@router.post(
    "/verify",
    response_model=VerifyResponse,
    responses={
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
    summary="Verificar publicamente se um link, domínio, código ou carteira é oficial",
    dependencies=[Depends(verify_rate_limit)],
)
def verify_item(
    payload: VerifyRequest,
    db: Session = Depends(get_db),
    signature_service: SignatureService = Depends(get_signature_service),
) -> VerifyResponse:
    return verification_service.verify_official_record(
        db,
        payload=payload,
        signature_service=signature_service,
    )


@router.post(
    "/records",
    response_model=OfficialRecordResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Cadastrar e assinar digitalmente um novo registro oficial",
)
def create_record(
    payload: OfficialRecordCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "security", "operator")),
    signature_service: SignatureService = Depends(get_signature_service),
) -> OfficialRecordResponse:
    return verification_service.create_official_record(
        db,
        payload=payload,
        current_user=current_user,
        signature_service=signature_service,
        ip_address=get_client_ip(request),
    )


@router.get(
    "/records",
    response_model=OfficialRecordListResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
    },
    summary="Listar registros oficiais cadastrados",
)
def list_records(
    record_type: RecordType | None = Query(default=None),
    record_status: RecordStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("admin", "security", "operator", "viewer")),
) -> OfficialRecordListResponse:
    return verification_service.list_official_records(
        db,
        record_type=record_type,
        record_status=record_status,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/records/{record_id}",
    response_model=OfficialRecordResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Obter detalhes de um registro oficial específico",
)
def get_record(
    record_id: uuid.UUID,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("admin", "security", "operator", "viewer")),
) -> OfficialRecordResponse:
    return verification_service.get_official_record(db, record_id=record_id)


@router.post(
    "/records/{record_id}/revoke",
    response_model=OfficialRecordResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Revogar um registro oficial comprometido ou descontinuado",
)
def revoke_record(
    record_id: uuid.UUID,
    payload: OfficialRecordRevoke,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "security")),
    signature_service: SignatureService = Depends(get_signature_service),
) -> OfficialRecordResponse:
    return verification_service.revoke_official_record(
        db,
        record_id=record_id,
        reason=payload.reason,
        current_user=current_user,
        signature_service=signature_service,
        ip_address=get_client_ip(request),
    )
