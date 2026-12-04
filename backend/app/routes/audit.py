"""Administrative audit trail query routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.database.connection import get_db
from app.database.models import AuditLog, User
from app.schemas.audit import AuditLogListResponse, AuditLogResponse
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/api/v1/audit-logs", tags=["Auditoria"])


@router.get(
    "",
    response_model=AuditLogListResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
    },
    summary="Consultar trilha de auditoria administrativa (admin e security)",
)
def list_audit_logs(
    action: str | None = Query(default=None, max_length=64),
    resource: str | None = Query(default=None, max_length=128),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("admin", "security")),
) -> AuditLogListResponse:
    filters = []
    if action:
        filters.append(AuditLog.action == action)
    if resource:
        filters.append(AuditLog.resource.ilike(f"%{resource.strip()}%"))

    total = db.execute(
        select(func.count()).select_from(AuditLog).where(*filters)
    ).scalar_one()
    rows = (
        db.execute(
            select(AuditLog)
            .where(*filters)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(row) for row in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )
