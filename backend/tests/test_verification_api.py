"""End-to-end tests for VerificationService, OfficialRecordRegistryService, and FastAPI routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.keys import LocalEd25519SigningProvider, VerifierKeyStore
from app.database.connection import Base, get_db
from app.database.models import OfficialRecordModel
from app.main import create_app
from app.routes.verification import (
    get_registry_service,
    get_verification_service,
    get_verifier_key_store,
)
from app.schemas.records import (
    OfficialRecordCreate,
    RecordStatus,
    VerificationClassification,
    VerificationReason,
)
from app.services.normalization import RecordType
from app.services.signature import SignatureService
from app.services.verification import OfficialRecordRegistryService, VerificationService


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def crypto_env():
    signer = LocalEd25519SigningProvider.generate_ephemeral("lina-test-key-2026")
    key_store = VerifierKeyStore()
    key_store.register_key(
        key_id=signer.key_id,
        public_key=signer.public_key(),
        description="Fictitious test public key",
    )
    signing_svc = SignatureService(key_store=key_store, signing_provider=signer)
    verify_only_svc = SignatureService(key_store=key_store, signing_provider=None)

    registry = OfficialRecordRegistryService(signature_service=signing_svc)
    verifier = VerificationService(signature_service=verify_only_svc)
    return key_store, registry, verifier


def test_register_sign_and_verify_all_record_types(db_session: Session, crypto_env) -> None:
    _, registry, verifier = crypto_env
    future = datetime.now(timezone.utc) + timedelta(days=30)

    samples = [
        (RecordType.DOMAIN, "ri.atlas-ficticia.com.br", "RI.ATLAS-FICTICIA.COM.BR"),
        (
            RecordType.LINK,
            "https://ri.atlas-ficticia.com.br/Comunicados?id=2026-01",
            "HTTPS://ri.atlas-ficticia.com.br:443/Comunicados?id=2026-01",
        ),
        (RecordType.MESSAGE_CODE, "COM-ATLAS-2026-009", "  COM-ATLAS-2026-009  "),
        (
            RecordType.WALLET,
            "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045",
            "0xd8da6bf26964af9d7eed9e03e53415d37aa96045",
        ),
    ]

    for r_type, register_val, query_val in samples:
        registry.register_record(
            db_session,
            OfficialRecordCreate(
                record_type=r_type,
                value=register_val,
                description=f"Registro fictício oficial ({r_type.value})",
                expires_at=future,
            ),
        )
        result = verifier.verify_by_value(db_session, record_type=r_type, value=query_val)
        assert result.classification == VerificationClassification.OFICIAL
        assert result.is_official is True
        assert result.reason == VerificationReason.VERIFIED_OFFICIAL
        assert result.record is not None


def test_unknown_record_is_not_recognized_and_never_labeled_fraud(
    db_session: Session, crypto_env
) -> None:
    _, _, verifier = crypto_env
    result = verifier.verify_by_value(
        db_session,
        record_type=RecordType.DOMAIN,
        value="nao-cadastrado-ainda.com.br",
    )
    assert result.classification == VerificationClassification.NAO_RECONHECIDO
    assert result.is_official is False
    assert result.reason == VerificationReason.RECORD_NOT_FOUND
    assert result.record is None
    assert "não indica automaticamente fraude" in result.public_message.lower()


def test_revoked_record_returns_not_recognized_with_revoked_reason(
    db_session: Session, crypto_env
) -> None:
    _, registry, verifier = crypto_env
    rec = registry.register_record(
        db_session,
        OfficialRecordCreate(
            record_type=RecordType.MESSAGE_CODE,
            value="COM-2026-REVOGAR",
            description="Comunicado fictício posteriormente revogado",
        ),
    )

    revoked = registry.revoke_record(db_session, record_id=rec.id)
    assert revoked.status == RecordStatus.REVOKED.value
    assert revoked.version == 2

    result = verifier.verify_by_value(
        db_session,
        record_type=RecordType.MESSAGE_CODE,
        value="COM-2026-REVOGAR",
    )
    assert result.classification == VerificationClassification.NAO_RECONHECIDO
    assert result.is_official is False
    assert result.reason == VerificationReason.RECORD_REVOKED
    assert result.public_status_code == "revoked"


def test_expired_record_returns_not_recognized_with_expired_reason(
    db_session: Session, crypto_env
) -> None:
    _, registry, verifier = crypto_env
    created = datetime.now(timezone.utc) - timedelta(days=10)
    expired_at = datetime.now(timezone.utc) - timedelta(minutes=1)

    registry.register_record(
        db_session,
        OfficialRecordCreate(
            record_type=RecordType.LINK,
            value="https://campanha.atlas-ficticia.com.br/oferta-2026",
            description="Link temporário já expirado",
            expires_at=expired_at,
        ),
        created_at=created,
    )

    result = verifier.verify_by_value(
        db_session,
        record_type=RecordType.LINK,
        value="https://campanha.atlas-ficticia.com.br/oferta-2026",
    )
    assert result.classification == VerificationClassification.NAO_RECONHECIDO
    assert result.is_official is False
    assert result.reason == VerificationReason.RECORD_EXPIRED
    assert result.public_status_code == "expired"


def test_tampering_database_without_resigning_is_detected(
    db_session: Session, crypto_env
) -> None:
    _, registry, verifier = crypto_env
    rec = registry.register_record(
        db_session,
        OfficialRecordCreate(
            record_type=RecordType.WALLET,
            value="0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045",
            description="Carteira institucional de tesouraria (fictícia)",
        ),
    )
    # Revoke legitimately (signed v2 as revoked)
    registry.revoke_record(db_session, record_id=rec.id)

    # Attacker tries to flip status back to active in DB without a valid signature
    db_row = db_session.get(OfficialRecordModel, rec.id)
    assert db_row is not None
    db_row.status = RecordStatus.ACTIVE.value
    db_session.commit()

    result = verifier.verify_by_value(
        db_session,
        record_type=RecordType.WALLET,
        value="0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045",
    )
    assert result.classification == VerificationClassification.NAO_RECONHECIDO
    assert result.is_official is False
    assert result.reason == VerificationReason.INVALID_SIGNATURE
    assert result.record is None


def test_tampering_version_without_resigning_is_detected(
    db_session: Session, crypto_env
) -> None:
    _, registry, verifier = crypto_env
    rec = registry.register_record(
        db_session,
        OfficialRecordCreate(
            record_type=RecordType.DOMAIN,
            value="pagamentos.atlas-ficticia.com.br",
            description="Domínio de pagamentos fictício",
        ),
    )

    db_row = db_session.get(OfficialRecordModel, rec.id)
    assert db_row is not None
    db_row.version = 99
    db_session.commit()

    result = verifier.verify_by_value(
        db_session,
        record_type=RecordType.DOMAIN,
        value="pagamentos.atlas-ficticia.com.br",
    )
    assert result.classification == VerificationClassification.NAO_RECONHECIDO
    assert result.reason == VerificationReason.MISSING_SIGNATURE


def test_fastapi_endpoints_end_to_end(db_session: Session, crypto_env) -> None:
    key_store, registry, verifier = crypto_env
    app = create_app()

    def _override_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_verifier_key_store] = lambda: key_store
    app.dependency_overrides[get_verification_service] = lambda: verifier
    app.dependency_overrides[get_registry_service] = lambda: registry

    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    keys_resp = client.get("/api/v1/keys/public")
    assert keys_resp.status_code == 200
    assert len(keys_resp.json()) == 1
    assert keys_resp.json()[0]["key_id"] == "lina-test-key-2026"

    # Register & sign a fictitious record
    create_resp = client.post(
        "/api/v1/records",
        json={
            "record_type": "link",
            "value": "https://ri.atlas-ficticia.com.br/fatos/2026-01",
            "description": "Comunicado oficial fictício de dividendos",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    record_id = created["id"]
    assert created["signature"]["algorithm"] == "Ed25519"

    # Public POST /verify -> OFICIAL
    verify_resp = client.post(
        "/api/v1/verify",
        json={
            "record_type": "link",
            "value": "HTTPS://RI.ATLAS-FICTICIA.COM.BR:443/fatos/2026-01",
        },
    )
    assert verify_resp.status_code == 200
    body = verify_resp.json()
    assert body["classification"] == "OFICIAL"
    assert body["is_official"] is True
    assert body["status_code"] == "official"
    assert body["record"]["id"] == record_id

    # Public GET /verify/{record_id} -> OFICIAL
    verify_id_resp = client.get(f"/api/v1/verify/{record_id}")
    assert verify_id_resp.status_code == 200
    assert verify_id_resp.json()["classification"] == "OFICIAL"

    # Invalid record_type -> 422
    bad_type_resp = client.post(
        "/api/v1/verify",
        json={"record_type": "whatsapp", "value": "+5511999999999"},
    )
    assert bad_type_resp.status_code == 422

    # Revoke -> NÃO RECONHECIDO
    revoke_resp = client.post(f"/api/v1/records/{record_id}/revoke")
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["status"] == "revoked"

    verify_revoked = client.get(
        "/api/v1/verify",
        params={
            "record_type": "link",
            "value": "https://ri.atlas-ficticia.com.br/fatos/2026-01",
        },
    )
    assert verify_revoked.status_code == 200
    assert verify_revoked.json()["classification"] == "NÃO RECONHECIDO"
    assert verify_revoked.json()["status_code"] == "revoked"

    # Non-existent UUID -> 404
    missing_id = client.get(f"/api/v1/verify/{uuid.uuid4()}")
    assert missing_id.status_code == 404
