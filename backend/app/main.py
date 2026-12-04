"""FastAPI application entrypoint for the LINA cryptography & verification module."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.database.connection import init_db
from app.routes.verification import router as verification_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="LINA Official Record Signing & Public Verification API",
        lifespan=lifespan,
    )
    app.include_router(verification_router)

    @app.get("/health", tags=["Health"])
    def healthcheck() -> dict[str, str]:
        return {"status": "ok", "service": "lina-crypto-verification"}

    return app


app = create_app()
