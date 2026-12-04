"""SQLAlchemy models for official_records and digital_signatures.

Aligned with section 6 of the LINA architecture specification.
Private keys are NEVER stored in any database table.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OfficialRecordModel(Base):
    """Stores official corporate links, domains, message codes, and wallets."""

    __tablename__ = "official_records"
    __table_args__ = (
        UniqueConstraint("record_type", "value", name="uq_official_records_type_value"),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    record_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active", index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    signatures: Mapped[List["DigitalSignatureModel"]] = relationship(
        back_populates="record",
        cascade="all, delete-orphan",
        order_by="DigitalSignatureModel.signed_at.desc()",
    )


class DigitalSignatureModel(Base):
    """Stores Ed25519 digital signature metadata for official_records."""

    __tablename__ = "digital_signatures"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    record_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("official_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    record_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    signature_format_version: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="lina-record-v1",
    )
    algorithm: Mapped[str] = mapped_column(String(32), nullable=False, default="Ed25519")
    signature: Mapped[str] = mapped_column(Text, nullable=False)
    public_key_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    signed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )

    record: Mapped["OfficialRecordModel"] = relationship(back_populates="signatures")
