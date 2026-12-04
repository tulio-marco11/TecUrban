"""Tests for canonical payload serialization and Ed25519 digital signatures."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import uuid

from app.core.config import Settings
from app.services.signature import (
    SignatureService,
    build_canonical_payload,
    generate_ed25519_keypair_pem,
)


def test_canonical_payload_is_deterministic_across_timezones() -> None:
    record_id = uuid.uuid4()
    utc_dt = datetime(2027, 6, 15, 15, 0, 0, tzinfo=timezone.utc)
    br_tz = timezone(timedelta(hours=-3))
    br_dt = utc_dt.astimezone(br_tz)

    p1 = build_canonical_payload(
        record_id=record_id,
        record_type="domain",
        normalized_value="lina.com.br",
        status="active",
        version=1,
        expires_at=utc_dt,
    )
    p2 = build_canonical_payload(
        record_id=record_id,
        record_type="domain",
        normalized_value="lina.com.br",
        status="active",
        version=1,
        expires_at=br_dt,
    )
    assert p1 == p2


def test_sign_and_verify_ed25519_and_reject_tampering(
    signature_service: SignatureService,
) -> None:
    payload = build_canonical_payload(
        record_id=uuid.uuid4(),
        record_type="wallet",
        normalized_value="0x742d35cc6634c0532925a3b844bc454e4438f44e",
        status="active",
        version=1,
        expires_at=None,
    )
    result = signature_service.sign_payload(payload)
    assert result.algorithm == "Ed25519"
    assert signature_service.verify_payload(
        canonical_payload=payload,
        signature_b64=result.signature,
        public_key_id=result.public_key_id,
        expected_payload_hash=result.payload_hash,
    )

    # Tampered payload must fail
    tampered = payload.replace("active", "revoked")
    assert not signature_service.verify_payload(
        canonical_payload=tampered,
        signature_b64=result.signature,
        public_key_id=result.public_key_id,
    )

    # Unknown public_key_id must fail closed
    assert not signature_service.verify_payload(
        canonical_payload=payload,
        signature_b64=result.signature,
        public_key_id="unknown-key-id",
    )


def test_key_rotation_verifies_historical_signatures(test_settings: Settings) -> None:
    old_priv, old_pub = generate_ed25519_keypair_pem()
    new_priv, new_pub = generate_ed25519_keypair_pem()

    old_settings = test_settings.model_copy(
        update={
            "SIGNING_PUBLIC_KEY_ID": "key-v1",
            "SIGNING_PRIVATE_KEY_PEM": old_priv,
            "SIGNING_PUBLIC_KEY_PEM": old_pub,
            "TRUSTED_PUBLIC_KEYS_JSON": None,
        }
    )
    old_signer = SignatureService(settings=old_settings)
    payload = build_canonical_payload(
        record_id=uuid.uuid4(),
        record_type="message_code",
        normalized_value="LINA-2026-001",
        status="active",
        version=1,
        expires_at=None,
    )
    old_sig = old_signer.sign_payload(payload)

    rotated_settings = test_settings.model_copy(
        update={
            "SIGNING_PUBLIC_KEY_ID": "key-v2",
            "SIGNING_PRIVATE_KEY_PEM": new_priv,
            "SIGNING_PUBLIC_KEY_PEM": new_pub,
            "TRUSTED_PUBLIC_KEYS_JSON": json.dumps({"key-v1": old_pub}),
        }
    )
    rotated_verifier = SignatureService(settings=rotated_settings)
    assert rotated_verifier.verify_payload(
        canonical_payload=payload,
        signature_b64=old_sig.signature,
        public_key_id="key-v1",
        expected_payload_hash=old_sig.payload_hash,
    )
