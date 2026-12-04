"""SQLAlchemy ORM models for the LINA MVP."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(Base):
    """Authorized platform user or administrator."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('admin', 'security', 'operator', 'viewer')",
            name="ck_users_role",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    created_records: Mapped[list[OfficialRecord]] = relationship(
        back_populates="creator", foreign_keys="OfficialRecord.created_by"
    )
    incidents: Mapped[list[Incident]] = relationship(
        back_populates="creator", foreign_keys="Incident.created_by"
    )
    audit_logs: Mapped[list[AuditLog]] = relationship(back_populates="user")


class OfficialRecord(Base):
    """Official link, domain, message code, or wallet address registered by the organization."""

    __tablename__ = "official_records"
    __table_args__ = (
        CheckConstraint(
            "record_type IN ('link', 'domain', 'message_code', 'wallet')",
            name="ck_official_records_record_type",
        ),
        CheckConstraint(
            "status IN ('active', 'revoked')",
            name="ck_official_records_status",
        ),
        CheckConstraint("version >= 1", name="ck_official_records_version_positive"),
        Index(
            "ix_official_records_type_normalized",
            "record_type",
            "normalized_value",
        ),
        Index(
            "uq_official_records_active_type_normalized",
            "record_type",
            "normalized_value",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    record_type: Mapped[str] = mapped_column(String(32), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    canonical_payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revocation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    creator: Mapped[User | None] = relationship(
        back_populates="created_records", foreign_keys=[created_by]
    )
    signatures: Mapped[list[DigitalSignature]] = relationship(
        back_populates="record",
        cascade="all, delete-orphan",
        order_by="DigitalSignature.signed_at.desc()",
    )
    incidents: Mapped[list[Incident]] = relationship(back_populates="affected_record")


class DigitalSignature(Base):
    """Detached cryptographic signature metadata for an official record version."""

    __tablename__ = "digital_signatures"
    __table_args__ = (
        Index("ix_digital_signatures_record_version", "record_id", "record_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("official_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    algorithm: Mapped[str] = mapped_column(
        String(32), nullable=False, default="Ed25519"
    )
    signature: Mapped[str] = mapped_column(Text, nullable=False)
    public_key_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    signed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    record: Mapped[OfficialRecord] = relationship(back_populates="signatures")


class Incident(Base):
    """Security incident tracked according to the 0-30 minute response protocol."""

    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_incidents_severity",
        ),
        CheckConstraint(
            "status IN ('open', 'investigating', 'contained', 'resolved', 'closed')",
            name="ck_incidents_status",
        ),
        CheckConstraint(
            "response_phase IN ('0_5_triage', '5_10_validation', '10_15_containment', "
            "'15_20_communication', '20_30_monitoring', 'post_incident')",
            name="ck_incidents_response_phase",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="open", index=True
    )
    response_phase: Mapped[str] = mapped_column(
        String(32), nullable=False, default="0_5_triage"
    )
    affected_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("official_records.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    creator: Mapped[User | None] = relationship(
        back_populates="incidents", foreign_keys=[created_by]
    )
    affected_record: Mapped[OfficialRecord | None] = relationship(
        back_populates="incidents"
    )


class AuditLog(Base):
    """Immutable administrative audit log for accountability and forensics."""

    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_created_at", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    user: Mapped[User | None] = relationship(back_populates="audit_logs")
