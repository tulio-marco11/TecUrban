"""Audit logging service for security-relevant administrative actions."""

from __future__ import annotations

from typing import Any
import uuid

from sqlalchemy.orm import Session

from app.database.models import AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource: str,
    user_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Persist an audit log entry inside the active database transaction."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource=resource,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
