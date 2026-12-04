"""Utility script to generate an Ed25519 keypair for local development.

Usage:
    python scripts/generate_keys.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.signature import generate_ed25519_keypair_pem


def main() -> None:
    private_pem, public_pem = generate_ed25519_keypair_pem()
    private_escaped = private_pem.strip().replace("\n", "\\n")
    public_escaped = public_pem.strip().replace("\n", "\\n")

    print("# Add these to backend/.env (NEVER commit private keys to Git):")
    print(f'SIGNING_PRIVATE_KEY_PEM="{private_escaped}"')
    print(f'SIGNING_PUBLIC_KEY_PEM="{public_escaped}"')


if __name__ == "__main__":
    main()
