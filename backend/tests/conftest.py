"""Pytest fixtures backed by a real PostgreSQL test database (`lina_test_db`)."""

from __future__ import annotations

from collections.abc import Generator
import os
from pathlib import Path
import secrets
from urllib.parse import urlsplit, urlunsplit

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import create_access_token, hash_password
from app.database.connection import get_db
from app.database.models import User
from app.main import create_app
from app.services.signature import (
    SignatureService,
    generate_ed25519_keypair_pem,
    get_signature_service,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _resolve_test_database_url() -> str:
    explicit = os.getenv("TEST_DATABASE_URL")
    if explicit:
        return explicit

    base_url = get_settings().DATABASE_URL
    parsed = urlsplit(base_url)
    return urlunsplit((parsed.scheme, parsed.netloc, "/lina_test_db", parsed.query, ""))


@pytest.fixture(scope="session")
def test_keypair() -> tuple[str, str]:
    """Generate an ephemeral Ed25519 keypair for the test session."""
    return generate_ed25519_keypair_pem()


@pytest.fixture(scope="session")
def test_settings(test_keypair: tuple[str, str]) -> Settings:
    """Create isolated test Settings backed by PostgreSQL lina_test_db."""
    private_pem, public_pem = test_keypair
    return Settings(
        ENVIRONMENT="testing",
        DATABASE_URL=_resolve_test_database_url(),
        JWT_SECRET_KEY=secrets.token_urlsafe(48),
        CORS_ORIGINS="http://localhost:5173,http://127.0.0.1:5173",
        SIGNING_PUBLIC_KEY_ID="lina-test-ed25519-v1",
        SIGNING_PRIVATE_KEY_PEM=private_pem,
        SIGNING_PUBLIC_KEY_PEM=public_pem,
        RATE_LIMIT_ENABLED=True,
        RATE_LIMIT_VERIFY_REQUESTS=60,
        RATE_LIMIT_VERIFY_WINDOW_SECONDS=60,
        RATE_LIMIT_AUTH_REQUESTS=15,
        RATE_LIMIT_AUTH_WINDOW_SECONDS=60,
    )


@pytest.fixture(scope="session")
def db_engine(test_settings: Settings):
    """Apply Alembic migrations to lina_test_db once per session."""
    previous_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = test_settings.DATABASE_URL
    get_settings.cache_clear()
    try:
        alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
        command.upgrade(alembic_cfg, "head")
    finally:
        if previous_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_url
        get_settings.cache_clear()

    engine = create_engine(test_settings.DATABASE_URL, pool_pre_ping=True, future=True)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine) -> Generator[Session, None, None]:
    """Provide a clean PostgreSQL session per test by truncating all app tables."""
    testing_session_local = sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE audit_logs, incidents, digital_signatures, "
                "official_records, users RESTART IDENTITY CASCADE"
            )
        )

    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def signature_service(test_settings: Settings) -> SignatureService:
    return SignatureService(settings=test_settings)


@pytest.fixture()
def client(
    db_session: Session,
    test_settings: Settings,
    signature_service: SignatureService,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to lina_test_db and isolated test settings."""
    rate_limiter.reset()
    monkeypatch.setattr("app.core.config.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.core.security.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.core.rate_limit.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.main.get_settings", lambda: test_settings)

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_signature_service] = lambda: signature_service

    with TestClient(app) as test_client:
        yield test_client


def _create_test_user(db: Session, *, name: str, email: str, password: str, role: str) -> User:
    user = User(
        name=name,
        email=email.lower(),
        password_hash=hash_password(password),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def admin_user(db_session: Session) -> User:
    return _create_test_user(
        db_session,
        name="Admin LINA",
        email="admin@lina.com.br",
        password="AdminPassword123!",
        role="admin",
    )


@pytest.fixture()
def security_user(db_session: Session) -> User:
    return _create_test_user(
        db_session,
        name="Security Analyst",
        email="security@lina.com.br",
        password="SecurityPassword123!",
        role="security",
    )


@pytest.fixture()
def operator_user(db_session: Session) -> User:
    return _create_test_user(
        db_session,
        name="Operator LINA",
        email="operator@lina.com.br",
        password="OperatorPassword123!",
        role="operator",
    )


@pytest.fixture()
def viewer_user(db_session: Session) -> User:
    return _create_test_user(
        db_session,
        name="Viewer LINA",
        email="viewer@lina.com.br",
        password="ViewerPassword123!",
        role="viewer",
    )


@pytest.fixture()
def make_auth_headers(test_settings: Settings, monkeypatch: pytest.MonkeyPatch):
    """Helper factory producing Authorization Bearer headers for a test user."""
    monkeypatch.setattr("app.core.security.get_settings", lambda: test_settings)

    def _build(user: User) -> dict[str, str]:
        token, _ = create_access_token(
            subject=str(user.id),
            role=user.role,
            email=user.email,
        )
        return {"Authorization": f"Bearer {token}"}

    return _build
