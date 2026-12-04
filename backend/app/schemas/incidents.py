"""Incident response schemas aligned with the 0-30 minute LINA protocol."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

IncidentSeverity = Literal["low", "medium", "high", "critical"]
IncidentStatus = Literal["open", "investigating", "contained", "resolved", "closed"]
ResponsePhase = Literal[
    "0_5_triage",
    "5_10_validation",
    "10_15_containment",
    "15_20_communication",
    "20_30_monitoring",
    "post_incident",
]


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=5000)
    severity: IncidentSeverity
    response_phase: ResponsePhase = "0_5_triage"
    affected_record_id: uuid.UUID | None = None
    revoke_affected_record: bool = False
    revocation_reason: str | None = Field(default=None, max_length=500)

    @field_validator("title", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Campo obrigatório não pode ser vazio.")
        return cleaned


class IncidentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=5, max_length=5000)
    severity: IncidentSeverity | None = None
    status: IncidentStatus | None = None
    response_phase: ResponsePhase | None = None


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str
    severity: IncidentSeverity
    status: IncidentStatus
    response_phase: ResponsePhase
    affected_record_id: uuid.UUID | None
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None


class IncidentListResponse(BaseModel):
    items: list[IncidentResponse]
    total: int
    limit: int
    offset: int
