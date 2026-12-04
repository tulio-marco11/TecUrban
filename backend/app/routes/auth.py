"""Authentication and administrative user management routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.rate_limit import get_client_ip, rate_limit_dependency
from app.core.security import get_current_user, require_roles
from app.database.connection import get_db
from app.database.models import User
from app.schemas.common import ErrorResponse
from app.schemas.user import (
    LoginRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from app.services import auth as auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["Autenticação e Usuários"])

auth_rate_limit = rate_limit_dependency(
    bucket="auth_login",
    max_requests_attr="RATE_LIMIT_AUTH_REQUESTS",
    window_seconds_attr="RATE_LIMIT_AUTH_WINDOW_SECONDS",
)


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        401: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
    summary="Autenticar usuário e obter token JWT",
    dependencies=[Depends(auth_rate_limit)],
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    return auth_service.authenticate_user(
        db,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    responses={401: {"model": ErrorResponse}},
    summary="Retornar dados do usuário autenticado",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Cadastrar novo usuário autorizado (somente admin)",
)
def create_user(
    payload: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
) -> UserResponse:
    return auth_service.create_user(
        db,
        payload=payload,
        actor_user=current_user,
        ip_address=get_client_ip(request),
    )


@router.get(
    "/users",
    response_model=list[UserResponse],
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
    },
    summary="Listar usuários cadastrados (somente admin)",
)
def list_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("admin")),
) -> list[UserResponse]:
    return auth_service.list_users(db, limit=limit, offset=offset)


@router.patch(
    "/users/{user_id}",
    response_model=UserResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Atualizar dados, papel ou status de um usuário (somente admin)",
)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
) -> UserResponse:
    return auth_service.update_user(
        db,
        target_user_id=user_id,
        payload=payload,
        actor_user=current_user,
        ip_address=get_client_ip(request),
    )
