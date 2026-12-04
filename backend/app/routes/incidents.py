"""Incident response API routes (0-30 minute LINA protocol)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError
from app.core.rate_limit import get_client_ip
from app.core.security import require_roles
from app.database.connection import get_db
from app.database.models import User
from app.schemas.common import ErrorResponse
from app.schemas.incidents import (
    IncidentCreate,
    IncidentListResponse,
    IncidentResponse,
    IncidentSeverity,
    IncidentStatus,
    IncidentUpdate,
)
from app.services import incidents as incidents_service
from app.services.signature import SignatureService, get_signature_service

router = APIRouter(prefix="/api/v1/incidents", tags=["Incidentes"])


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Registrar um incidente e, opcionalmente, revogar o registro oficial afetado",
)
def create_incident(
    payload: IncidentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "security", "operator")),
    signature_service: SignatureService = Depends(get_signature_service),
) -> IncidentResponse:
    if payload.revoke_affected_record and current_user.role not in {"admin", "security"}:
        raise ForbiddenError(
            "Somente perfis 'admin' ou 'security' podem revogar registros oficiais na criação de incidentes."
        )
    return incidents_service.create_incident(
        db,
        payload=payload,
        current_user=current_user,
        signature_service=signature_service,
        ip_address=get_client_ip(request),
    )


@router.get(
    "",
    response_model=IncidentListResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
    },
    summary="Listar incidentes registrados",
)
def list_incidents(
    severity: IncidentSeverity | None = Query(default=None),
    incident_status: IncidentStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("admin", "security", "operator", "viewer")),
) -> IncidentListResponse:
    return incidents_service.list_incidents(
        db,
        severity=severity,
        incident_status=incident_status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Consultar detalhes de um incidente",
)
def get_incident(
    incident_id: uuid.UUID,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("admin", "security", "operator", "viewer")),
) -> IncidentResponse:
    return incidents_service.get_incident(db, incident_id=incident_id)


@router.patch(
    "/{incident_id}",
    response_model=IncidentResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Atualizar status, gravidade ou fase do protocolo de resposta a incidentes",
)
def update_incident(
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "security", "operator")),
) -> IncidentResponse:
    return incidents_service.update_incident(
        db,
        incident_id=incident_id,
        payload=payload,
        current_user=current_user,
        ip_address=get_client_ip(request),
    )
