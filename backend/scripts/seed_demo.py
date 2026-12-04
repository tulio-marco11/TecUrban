"""Seed realistic demo data into lina_db (admin user + signed official records).

Idempotent: safe to run multiple times without creating duplicates.

Usage:
    python scripts/seed_demo.py
"""

from __future__ import annotations

import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.database.connection import SessionLocal
from app.database.models import OfficialRecord, User
from app.schemas.records import OfficialRecordCreate
from app.schemas.user import UserCreate
from app.services.auth import create_user
from app.services.normalization import normalize_record_value
from app.services.signature import SignatureService
from app.services.verification import create_official_record

DEMO_RECORDS = [
    {
        "record_type": "domain",
        "value": "aurora.finance",
        "description": "Aurora Digital Assets — Domínio oficial da plataforma de ativos digitais",
    },
    {
        "record_type": "link",
        "value": "https://aurora.finance/comunicados/2026",
        "description": "Portal oficial de comunicados ao investidor da Aurora Digital Assets",
    },
    {
        "record_type": "message_code",
        "value": "LINA-2026-0001",
        "description": "Comunicado oficial de validação institucional LINA 2026",
    },
    {
        "record_type": "wallet",
        "value": "0x71C7656EC7ab88b098defB751B7401B5f6d8976F",
        "description": "Carteira institucional oficial Ethereum — Aurora Digital Assets",
    },
]


def main() -> None:
    admin_email = os.getenv("LINA_ADMIN_EMAIL", "admin@lina.com.br").strip().lower()
    admin_password = os.getenv("LINA_ADMIN_PASSWORD", "AdminLina2026!Secure")
    admin_name = os.getenv("LINA_ADMIN_NAME", "Administrador LINA")

    sig_service = SignatureService()

    with SessionLocal() as db:
        admin = db.execute(
            select(User).where(User.email == admin_email)
        ).scalar_one_or_none()
        if admin is None:
            created = create_user(
                db,
                payload=UserCreate(
                    name=admin_name,
                    email=admin_email,
                    password=admin_password,
                    role="admin",
                ),
            )
            admin = db.execute(select(User).where(User.id == created.id)).scalar_one()
            print(f"[OK] Admin criado: {admin.email}")
        else:
            print(f"[OK] Admin já existente: {admin.email}")

        for item in DEMO_RECORDS:
            normalized = normalize_record_value(item["record_type"], item["value"])
            exists = db.execute(
                select(OfficialRecord).where(
                    OfficialRecord.record_type == item["record_type"],
                    OfficialRecord.normalized_value == normalized,
                    OfficialRecord.status == "active",
                )
            ).scalar_one_or_none()
            if exists is not None:
                print(f"[SKIP] Registro ativo já existe: {item['record_type']} -> {normalized}")
                continue

            created_rec = create_official_record(
                db,
                payload=OfficialRecordCreate(
                    record_type=item["record_type"],  # type: ignore[arg-type]
                    value=item["value"],
                    description=item["description"],
                ),
                current_user=admin,
                signature_service=sig_service,
            )
            print(
                f"[OK] Registro oficial assinado: {created_rec.record_type} -> "
                f"{created_rec.normalized_value} (key={created_rec.latest_signature.public_key_id if created_rec.latest_signature else 'none'})"
            )


if __name__ == "__main__":
    main()
