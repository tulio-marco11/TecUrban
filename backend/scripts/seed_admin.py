"""CLI utility to securely create an initial administrator account.

Usage:
    python scripts/seed_admin.py --name "Admin LINA" --email admin@lina.com.br --password "..."
    # Or set LINA_ADMIN_EMAIL / LINA_ADMIN_PASSWORD in the environment.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.database.connection import SessionLocal
from app.database.models import User
from app.schemas.user import UserCreate
from app.services.auth import create_user


def main() -> None:
    parser = argparse.ArgumentParser(description="Create initial LINA administrator user.")
    parser.add_argument("--name", default=os.getenv("LINA_ADMIN_NAME", "Administrador LINA"))
    parser.add_argument("--email", default=os.getenv("LINA_ADMIN_EMAIL"))
    parser.add_argument("--password", default=os.getenv("LINA_ADMIN_PASSWORD"))
    args = parser.parse_args()

    if not args.email or not args.password:
        print(
            "Erro: informe --email e --password (ou defina LINA_ADMIN_EMAIL e LINA_ADMIN_PASSWORD).",
            file=sys.stderr,
        )
        sys.exit(1)

    with SessionLocal() as db:
        existing = db.execute(
            select(User).where(User.email == args.email.strip().lower())
        ).scalar_one_or_none()
        if existing is not None:
            print(f"Usuário já existe: {existing.email} (role={existing.role})")
            return

        payload = UserCreate(
            name=args.name,
            email=args.email,
            password=args.password,
            role="admin",
        )
        created = create_user(db, payload=payload)
        print(f"Administrador criado com sucesso: {created.email} (id={created.id})")


if __name__ == "__main__":
    main()
