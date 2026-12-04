"""Mandatory cryptographic tests for Ed25519 signing, canonicalization, and tamper detection."""

from __future__ import annotations

import base64
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.core.keys import LocalEd25519SigningProvider, VerifierKeyStore
from app.schemas.records import VerificationReason
from app.services.signature import (
    CANONICAL_FORMAT_VERSION,
    CanonicalSerializationError,
    SignatureService,
    SigningNotConfiguredError,
)


def _sample_record_dict() -> dict:
    now = datetime(2026, 12, 3, 21, 0, 0, tzinfo=timezone.utc)
    return {
        "id": str(uuid.uuid4()),
        "record_type": "domain",
        "value": "ri.ficticia-invest.com.br",
        "description": "Portal oficial de Relação com Investidores (fictício)",
        "status": "active",
        "created_at": now,
        "expires_at": now + timedelta(days=90),
        "version": 1,
    }


def _make_services(key_id: str = "lina-test-key-1") -> tuple[SignatureService, SignatureService]:
    signer = LocalEd25519SigningProvider.generate_ephemeral(key_id=key_id)
    key_store = VerifierKeyStore()
    key_store.register_key(key_id=key_id, public_key=signer.public_key())

    signing_svc = SignatureService(key_store=key_store, signing_provider=signer)
    verify_only_svc = SignatureService(key_store=key_store, signing_provider=None)
    return signing_svc, verify_only_svc


def test_valid_signature_verifies_successfully() -> None:
    signing_svc, verify_only_svc = _make_services()
    record = _sample_record_dict()

    signed = signing_svc.sign_record(record)
    outcome = verify_only_svc.verify_record_signature(
        record,
        signature_b64=signed.signature_b64,
        public_key_id=signed.public_key_id,
        format_version=signed.format_version,
    )

    assert outcome.valid is True
    assert outcome.reason == VerificationReason.VERIFIED_OFFICIAL


def test_verification_only_service_cannot_sign() -> None:
    _, verify_only_svc = _make_services()
    with pytest.raises(SigningNotConfiguredError):
        verify_only_svc.sign_record(_sample_record_dict())


def test_altered_signature_is_rejected() -> None:
    signing_svc, verify_only_svc = _make_services()
    record = _sample_record_dict()
    signed = signing_svc.sign_record(record)

    raw_sig = bytearray(base64.b64decode(signed.signature_b64))
    raw_sig[0] ^= 0xFF
    tampered_b64 = base64.b64encode(bytes(raw_sig)).decode("ascii")

    outcome = verify_only_svc.verify_record_signature(
        record,
        signature_b64=tampered_b64,
        public_key_id=signed.public_key_id,
        format_version=signed.format_version,
    )
    assert outcome.valid is False
    assert outcome.reason == VerificationReason.INVALID_SIGNATURE


def test_incorrect_public_key_is_rejected() -> None:
    signing_svc, _ = _make_services("lina-key-a")
    record = _sample_record_dict()
    signed = signing_svc.sign_record(record)

    # Register a DIFFERENT public key under the same key_id
    other_signer = LocalEd25519SigningProvider.generate_ephemeral("lina-key-a")
    wrong_store = VerifierKeyStore()
    wrong_store.register_key("lina-key-a", other_signer.public_key())
    wrong_verifier = SignatureService(key_store=wrong_store, signing_provider=None)

    outcome = wrong_verifier.verify_record_signature(
        record,
        signature_b64=signed.signature_b64,
        public_key_id=signed.public_key_id,
        format_version=signed.format_version,
    )
    assert outcome.valid is False
    assert outcome.reason == VerificationReason.INVALID_SIGNATURE

    # Unknown key_id is also rejected
    empty_verifier = SignatureService(key_store=VerifierKeyStore(), signing_provider=None)
    unknown_outcome = empty_verifier.verify_record_signature(
        record,
        signature_b64=signed.signature_b64,
        public_key_id=signed.public_key_id,
        format_version=signed.format_version,
    )
    assert unknown_outcome.valid is False
    assert unknown_outcome.reason == VerificationReason.UNTRUSTED_PUBLIC_KEY


@pytest.mark.parametrize(
    "field_to_mutate,new_value",
    [
        ("value", "evil-ficticia-invest.com.br"),
        ("status", "revoked"),
        ("expires_at", datetime(2030, 1, 1, tzinfo=timezone.utc)),
        ("expires_at", None),
        ("id", str(uuid.uuid4())),
        ("version", 2),
        ("description", "Descrição alterada maliciosamente"),
        ("record_type", "message_code"),
        ("created_at", datetime(2025, 1, 1, tzinfo=timezone.utc)),
    ],
)
def test_data_modified_after_signing_is_detected(field_to_mutate: str, new_value) -> None:
    signing_svc, verify_only_svc = _make_services()
    record = _sample_record_dict()
    signed = signing_svc.sign_record(record)

    tampered = dict(record)
    if field_to_mutate == "record_type":
        tampered["record_type"] = "message_code"
        tampered["value"] = "COM-FAKE-01"
    else:
        tampered[field_to_mutate] = new_value

    outcome = verify_only_svc.verify_record_signature(
        tampered,
        signature_b64=signed.signature_b64,
        public_key_id=signed.public_key_id,
        format_version=signed.format_version,
    )
    assert outcome.valid is False
    assert outcome.reason == VerificationReason.INVALID_SIGNATURE


@pytest.mark.parametrize(
    "missing_field",
    [
        "id",
        "record_type",
        "value",
        "description",
        "status",
        "created_at",
        "expires_at",
        "version",
    ],
)
def test_missing_required_fields_fail_signing_and_verification(missing_field: str) -> None:
    signing_svc, verify_only_svc = _make_services()
    record = _sample_record_dict()
    signed = signing_svc.sign_record(record)

    incomplete = dict(record)
    del incomplete[missing_field]

    with pytest.raises(CanonicalSerializationError):
        signing_svc.sign_record(incomplete)

    outcome = verify_only_svc.verify_record_signature(
        incomplete,
        signature_b64=signed.signature_b64,
        public_key_id=signed.public_key_id,
        format_version=signed.format_version,
    )
    assert outcome.valid is False
    assert outcome.reason == VerificationReason.MALFORMED_RECORD_DATA


def test_invalid_record_type_fails_signing() -> None:
    signing_svc, _ = _make_services()
    bad_record = _sample_record_dict()
    bad_record["record_type"] = "invalid_type"

    with pytest.raises(CanonicalSerializationError):
        signing_svc.sign_record(bad_record, format_version=CANONICAL_FORMAT_VERSION)


def test_documented_fictitious_examples_verify_against_public_key() -> None:
    import json
    from pathlib import Path

    examples_path = Path(__file__).resolve().parents[2] / "docs" / "examples" / "fictitious_records.json"
    bundle = json.loads(examples_path.read_text(encoding="utf-8"))

    key_info = bundle["trusted_public_key"]
    store = VerifierKeyStore()
    store.register_key_material(key_info["key_id"], key_info["public_key_pem"])
    verifier = SignatureService(key_store=store, signing_provider=None)

    assert len(bundle["examples"]) >= 4
    for entry in bundle["examples"]:
        sig_meta = entry["digital_signature"]
        outcome = verifier.verify_record_signature(
            entry["record"],
            signature_b64=sig_meta["signature"],
            public_key_id=sig_meta["public_key_id"],
            format_version=sig_meta["signature_format_version"],
            algorithm=sig_meta["algorithm"],
        )
        assert outcome.valid is True
        assert outcome.reason == VerificationReason.VERIFIED_OFFICIAL
