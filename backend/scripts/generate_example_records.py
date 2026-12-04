"""Generate fictitious signed official records for LINA demonstrations and docs.

Uses an isolated ephemeral keypair (never for production use).
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.keys import (
    LocalEd25519SigningProvider,
    VerifierKeyStore,
    serialize_public_key_b64,
    serialize_public_key_pem,
)
from app.schemas.records import RecordStatus, SignableRecordData
from app.services.normalization import RecordType, normalize_record_value
from app.services.signature import SignatureService, build_canonical_payload_dict, serialize_canonical_json


def build_fictitious_examples() -> dict:
    key_id = "lina-demo-fictitious-2026-01"
    signer = LocalEd25519SigningProvider.generate_ephemeral(key_id=key_id)
    key_store = VerifierKeyStore()
    key_store.register_key(key_id, signer.public_key(), description="Fictitious demo key")
    service = SignatureService(key_store=key_store, signing_provider=signer)

    base_time = datetime(2026, 12, 3, 21, 0, 0, tzinfo=timezone.utc)
    samples = [
        {
            "id": uuid.UUID("11111111-1111-4111-8111-111111111101"),
            "record_type": RecordType.DOMAIN,
            "value": normalize_record_value(RecordType.DOMAIN, "ri.atlas-invest-ficticia.com.br"),
            "description": "Domínio oficial fictício de Relações com Investidores da Atlas Invest",
            "status": RecordStatus.ACTIVE,
            "created_at": base_time,
            "expires_at": base_time + timedelta(days=365),
            "version": 1,
        },
        {
            "id": uuid.UUID("11111111-1111-4111-8111-111111111102"),
            "record_type": RecordType.LINK,
            "value": normalize_record_value(
                RecordType.LINK,
                "https://ri.atlas-invest-ficticia.com.br/comunicados/FatoRelevante-2026-01",
            ),
            "description": "Comunicado oficial fictício sobre distribuição de proventos 2026",
            "status": RecordStatus.ACTIVE,
            "created_at": base_time,
            "expires_at": base_time + timedelta(days=180),
            "version": 1,
        },
        {
            "id": uuid.UUID("11111111-1111-4111-8111-111111111103"),
            "record_type": RecordType.MESSAGE_CODE,
            "value": normalize_record_value(RecordType.MESSAGE_CODE, "ATLAS-COM-2026-0042"),
            "description": "Código verificável de comunicado enviado por e-mail aos acionistas",
            "status": RecordStatus.ACTIVE,
            "created_at": base_time,
            "expires_at": None,
            "version": 1,
        },
        {
            "id": uuid.UUID("11111111-1111-4111-8111-111111111104"),
            "record_type": RecordType.WALLET,
            "value": normalize_record_value(
                RecordType.WALLET, "0xd8da6bf26964af9d7eed9e03e53415d37aa96045"
            ),
            "description": "Carteira EVM institucional fictícia (uso exclusivo de demonstração)",
            "status": RecordStatus.ACTIVE,
            "created_at": base_time,
            "expires_at": base_time + timedelta(days=365),
            "version": 1,
        },
        {
            "id": uuid.UUID("11111111-1111-4111-8111-111111111105"),
            "record_type": RecordType.DOMAIN,
            "value": normalize_record_value(
                RecordType.DOMAIN, "antiga-campanha.atlas-invest-ficticia.com.br"
            ),
            "description": "Domínio promocional fictício revogado após encerramento",
            "status": RecordStatus.REVOKED,
            "created_at": base_time - timedelta(days=30),
            "expires_at": base_time + timedelta(days=60),
            "version": 2,
        },
    ]

    output_records = []
    for item in samples:
        signable = SignableRecordData(**item)
        sig = service.sign_record(signable)
        canonical_dict = build_canonical_payload_dict(signable, public_key_id=key_id)
        output_records.append(
            {
                "record": canonical_dict,
                "canonical_json": serialize_canonical_json(canonical_dict),
                "digital_signature": {
                    "record_id": canonical_dict["id"],
                    "record_version": canonical_dict["version"],
                    "signature_format_version": sig.format_version,
                    "algorithm": sig.algorithm,
                    "public_key_id": sig.public_key_id,
                    "signature": sig.signature_b64,
                    "signed_at": sig.signed_at.isoformat(),
                },
            }
        )

    return {
        "note": "Fictitious development examples only. Do not use demo keys in production.",
        "trusted_public_key": {
            "key_id": key_id,
            "algorithm": "Ed25519",
            "public_key_b64": serialize_public_key_b64(signer.public_key()),
            "public_key_pem": serialize_public_key_pem(signer.public_key()),
        },
        "examples": output_records,
    }


if __name__ == "__main__":
    print(json.dumps(build_fictitious_examples(), indent=2, ensure_ascii=False))
