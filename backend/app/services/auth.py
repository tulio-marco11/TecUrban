"""Authentication and user management service."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import (
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.database.models import User, utcnow
from app.schemas.user import LoginRequest, TokenResponse, UserCreate, UserResponse, UserUpdate
from app.services.audit import record_audit_log


def authenticate_user(
    db: Session,
    *,
    payload: LoginRequest,
    ip_address: str | None = None,
) -> TokenResponse:
    """Authenticate a user by email and password, returning a signed JWT."""
    normalized_email = payload.email.strip().lower()
    user = db.execute(
        select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()

    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        record_audit_log(
            db,
            action="LOGIN_FAILED",
            resource=f"users:{normalized_email}",
            user_id=user.id if user else None,
            details={"reason": "invalid_credentials_or_inactive"},
            ip_address=ip_address,
        )
        db.commit()
        raise UnauthorizedError("E-mail ou senha inválidos.")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        user.updated_at = utcnow()

    token, expires_in = create_access_token(
        subject=str(user.id),
        role=user.role,
        email=user.email,
    )
    record_audit_log(
        db,
        action="LOGIN_SUCCESS",
        resource=f"users:{user.id}",
        user_id=user.id,
        details={"role": user.role},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


def create_user(
    db: Session,
    *,
    payload: UserCreate,
    actor_user: User | None = None,
    ip_address: str | None = None,
) -> UserResponse:
    """Create a new user with an Argon2id password hash."""
    normalized_email = payload.email.strip().lower()
    existing = db.execute(
        select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Já existe um usuário cadastrado com este e-mail.")

    user = User(
        name=payload.name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        action="USER_CREATED",
        resource=f"users:{user.id}",
        user_id=actor_user.id if actor_user else None,
        details={"email": user.email, "role": user.role},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)


def list_users(db: Session, *, limit: int = 50, offset: int = 0) -> list[UserResponse]:
    """List platform users (admin only)."""
    users = (
        db.execute(
            select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
        )
        .scalars()
        .all()
    )
    return [UserResponse.model_validate(u) for u in users]


def update_user(
    db: Session,
    *,
    target_user_id: uuid.UUID,
    payload: UserUpdate,
    actor_user: User,
    ip_address: str | None = None,
) -> UserResponse:
    """Update a user's profile, role, or active status (admin only)."""
    target = db.execute(
        select(User).where(User.id == target_user_id)
    ).scalar_one_or_none()
    if target is None:
        raise NotFoundError("Usuário não encontrado.")

    if target.id == actor_user.id:
        if payload.is_active is False:
            raise ForbiddenError("Um administrador não pode desativar a própria conta.")
        if payload.role is not None and payload.role != "admin":
            raise ForbiddenError("Um administrador não pode remover o próprio perfil admin.")

    changes: dict[str, object] = {}
    if payload.name is not None:
        target.name = payload.name.strip()
        changes["name"] = target.name
    if payload.role is not None:
        target.role = payload.role
        changes["role"] = target.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
        changes["is_active"] = target.is_active

    target.updated_at = utcnow()
    record_audit_log(
        db,
        action="USER_UPDATED",
        resource=f"users:{target.id}",
        user_id=actor_user.id,
        details=changes,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(target)
    return UserResponse.model_validate(target)
