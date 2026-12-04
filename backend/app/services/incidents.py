"""Incident response service implementing the 0-30 minute LINA containment workflow."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationBusinessError
from app.database.models import Incident, OfficialRecord, User, utcnow
from app.schemas.incidents import (
    IncidentCreate,
    IncidentListResponse,
    IncidentResponse,
    IncidentUpdate,
)
from app.services.audit import record_audit_log
from app.services.signature import SignatureService
from app.services.verification import revoke_official_record


def create_incident(
    db: Session,
    *,
    payload: IncidentCreate,
    current_user: User,
    signature_service: SignatureService,
    ip_address: str | None = None,
) -> IncidentResponse:
    """Register a security incident and optionally contain it by revoking the affected record."""
    if payload.revoke_affected_record and payload.affected_record_id is None:
        raise ValidationBusinessError(
            "Para revogar um registro durante a criação do incidente, informe affected_record_id."
        )

    if payload.affected_record_id is not None:
        record = db.execute(
            select(OfficialRecord).where(OfficialRecord.id == payload.affected_record_id)
        ).scalar_one_or_none()
        if record is None:
            raise NotFoundError("Registro oficial vinculado ao incidente não encontrado.")

    initial_status = "contained" if payload.revoke_affected_record else "open"
    initial_phase = (
        "10_15_containment" if payload.revoke_affected_record else payload.response_phase
    )

    incident = Incident(
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        status=initial_status,
        response_phase=initial_phase,
        affected_record_id=payload.affected_record_id,
        created_by=current_user.id,
    )
    db.add(incident)
    db.flush()

    if payload.revoke_affected_record and payload.affected_record_id is not None:
        reason = (
            payload.revocation_reason.strip()
            if payload.revocation_reason and payload.revocation_reason.strip()
            else f"Contenção do incidente {incident.id}: {payload.title}"
        )
        revoke_official_record(
            db,
            record_id=payload.affected_record_id,
            reason=reason,
            current_user=current_user,
            signature_service=signature_service,
            ip_address=ip_address,
            commit=False,
        )

    record_audit_log(
        db,
        action="INCIDENT_CREATED",
        resource=f"incidents:{incident.id}",
        user_id=current_user.id,
        details={
            "severity": incident.severity,
            "status": incident.status,
            "response_phase": incident.response_phase,
            "affected_record_id": (
                str(incident.affected_record_id) if incident.affected_record_id else None
            ),
            "revoked_affected_record": payload.revoke_affected_record,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(incident)
    return IncidentResponse.model_validate(incident)


def list_incidents(
    db: Session,
    *,
    severity: str | None = None,
    incident_status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> IncidentListResponse:
    """List incidents with optional filters and pagination."""
    filters = []
    if severity:
        filters.append(Incident.severity == severity)
    if incident_status:
        filters.append(Incident.status == incident_status)

    total = db.execute(
        select(func.count()).select_from(Incident).where(*filters)
    ).scalar_one()
    items = (
        db.execute(
            select(Incident)
            .where(*filters)
            .order_by(Incident.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return IncidentListResponse(
        items=[IncidentResponse.model_validate(item) for item in items],
        total=int(total),
        limit=limit,
        offset=offset,
    )


def get_incident(db: Session, *, incident_id: uuid.UUID) -> IncidentResponse:
    """Fetch a single incident by ID."""
    incident = db.execute(
        select(Incident).where(Incident.id == incident_id)
    ).scalar_one_or_none()
    if incident is None:
        raise NotFoundError("Incidente não encontrado.")
    return IncidentResponse.model_validate(incident)


def update_incident(
    db: Session,
    *,
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
    current_user: User,
    ip_address: str | None = None,
) -> IncidentResponse:
    """Update incident status, severity, or response phase."""
    incident = db.execute(
        select(Incident).where(Incident.id == incident_id)
    ).scalar_one_or_none()
    if incident is None:
        raise NotFoundError("Incidente não encontrado.")

    changes: dict[str, object] = {}
    if payload.title is not None:
        incident.title = payload.title.strip()
        changes["title"] = incident.title
    if payload.description is not None:
        incident.description = payload.description.strip()
        changes["description"] = "updated"
    if payload.severity is not None:
        incident.severity = payload.severity
        changes["severity"] = incident.severity
    if payload.response_phase is not None:
        incident.response_phase = payload.response_phase
        changes["response_phase"] = incident.response_phase
    if payload.status is not None:
        incident.status = payload.status
        changes["status"] = incident.status
        if payload.status in {"resolved", "closed"} and incident.resolved_at is None:
            incident.resolved_at = utcnow()
        elif payload.status in {"open", "investigating", "contained"}:
            incident.resolved_at = None

    incident.updated_at = utcnow()
    record_audit_log(
        db,
        action="INCIDENT_UPDATED",
        resource=f"incidents:{incident.id}",
        user_id=current_user.id,
        details=changes,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(incident)
    return IncidentResponse.model_validate(incident)
