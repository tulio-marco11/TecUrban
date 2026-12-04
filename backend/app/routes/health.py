"""Health check and public cryptographic metadata routes."""

from __future__ import annotations

from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.connection import check_database_connection, get_db
from app.schemas.common import HealthResponse, PublicKeyResponse
from app.services.signature import SignatureService, get_signature_service

logger = logging.getLogger("lina.health")

router = APIRouter(tags=["Infraestrutura"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Verificar saúde da API e conectividade com o PostgreSQL",
)
def health_check(
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    db_ok = False
    try:
        db_ok = check_database_connection(db)
    except SQLAlchemyError:
        logger.exception("Health check database probe failed.")
        db_ok = False

    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        database="connected" if db_ok else "disconnected",
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/api/v1/public-key",
    response_model=PublicKeyResponse,
    summary="Obter chave pública confiável para verificação de assinaturas digitais",
)
def get_public_key(
    signature_service: SignatureService = Depends(get_signature_service),
) -> PublicKeyResponse:
    key_id, pem = signature_service.get_public_key_pem()
    return PublicKeyResponse(
        public_key_id=key_id,
        algorithm=signature_service.ALGORITHM,
        public_key_pem=pem,
    )
