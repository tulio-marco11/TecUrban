"""Type-specific input validation and canonical normalization for official records.

Security rules:
- Preserve semantic meaning (e.g., subdomains are preserved, path case is preserved).
- Reject control chars, backslashes in URLs, embedded credentials, double dots, and
  unsupported schemes.
- Support EVM (lowercase canonical), Bech32 (lowercase canonical), and Base58
  (case-preserved) wallet addresses safely.
"""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit

from app.core.exceptions import ValidationBusinessError

DOMAIN_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
MESSAGE_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9._:/-]{2,127}$")
EVM_WALLET_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
BECH32_WALLET_RE = re.compile(r"^(?:bc1|tb1)[a-z0-9]{25,87}$", re.IGNORECASE)
BASE58_WALLET_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def _reject_control_chars(value: str) -> None:
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValidationBusinessError(
            "O valor informado contém caracteres de controle não permitidos."
        )


def normalize_domain(raw_value: str) -> str:
    """Validate and normalize a domain name (IDNA ASCII lowercase, max 1 trailing FQDN dot)."""
    value = raw_value.strip()
    _reject_control_chars(value)
    if not value or any(ch.isspace() for ch in value):
        raise ValidationBusinessError("Domínio inválido: não deve conter espaços ou ser vazio.")
    if any(token in value for token in ("://", "/", "?", "#", "@", ":", "\\")):
        raise ValidationBusinessError(
            "Domínio inválido: informe apenas o nome de domínio (ex: exemplo.com.br), sem protocolo, porta ou caminho."
        )

    cleaned = value[:-1] if value.endswith(".") else value
    if not cleaned or cleaned.startswith(".") or ".." in cleaned:
        raise ValidationBusinessError("Domínio inválido: posicionamento incorreto de pontos.")

    try:
        ascii_domain = cleaned.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValidationBusinessError("Domínio inválido na codificação IDNA.") from exc

    if len(ascii_domain) > 253 or "." not in ascii_domain:
        raise ValidationBusinessError(
            "Domínio inválido: informe um domínio completo válido (ex: empresa.com.br)."
        )

    labels = ascii_domain.split(".")
    if any(not DOMAIN_LABEL_RE.match(label) for label in labels):
        raise ValidationBusinessError("Domínio contém rótulos inválidos.")
    if len(labels[-1]) < 2 or labels[-1].isdigit():
        raise ValidationBusinessError("TLD do domínio inválido.")
    return ascii_domain


def normalize_link(raw_value: str) -> str:
    """Validate and normalize an HTTP/HTTPS URL safely without altering path/query meaning."""
    value = raw_value.strip()
    _reject_control_chars(value)
    if not value or any(ch.isspace() for ch in value):
        raise ValidationBusinessError("Link inválido: não deve conter espaços ou ser vazio.")
    if "\\" in value:
        raise ValidationBusinessError("Link inválido: barras invertidas não são permitidas.")
    if len(value) > 2048:
        raise ValidationBusinessError("Link excede o limite máximo de 2048 caracteres.")

    parsed = urlsplit(value)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise ValidationBusinessError(
            "Link inválido: somente os protocolos http e https são permitidos."
        )
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValidationBusinessError(
            "Link inválido: credenciais embutidas na URL não são permitidas."
        )
    if not parsed.hostname:
        raise ValidationBusinessError("Link inválido: hostname ausente.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise ValidationBusinessError("Link inválido: porta inválida.") from exc

    if port is not None and not (1 <= port <= 65535):
        raise ValidationBusinessError("Link inválido: porta fora do intervalo válido.")

    hostname = normalize_domain(parsed.hostname)
    include_port = port is not None and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    )
    netloc = f"{hostname}:{port}" if include_port else hostname

    path = parsed.path or "/"
    # Drop client-side fragments (#...); preserve path case and query strictly
    return urlunsplit((scheme, netloc, path, parsed.query, ""))


def normalize_message_code(raw_value: str) -> str:
    """Validate and normalize an official communication/message code."""
    value = unicodedata.normalize("NFC", raw_value.strip()).upper()
    _reject_control_chars(value)
    if not MESSAGE_CODE_RE.match(value):
        raise ValidationBusinessError(
            "Código de comunicado inválido: use 3 a 128 caracteres alfanuméricos, '.', '_', ':', '/' ou '-'."
        )
    return value


def normalize_wallet(raw_value: str) -> str:
    """Validate and normalize a blockchain wallet address safely per address format.

    - EVM (0x + 40 hex chars): normalized to lowercase canonical form.
    - Bitcoin Bech32 (bc1/tb1): normalized to lowercase.
    - Base58 (Solana / Legacy BTC): case-preserved to avoid address collisions.
    """
    value = raw_value.strip()
    _reject_control_chars(value)
    if not value or any(ch.isspace() for ch in value):
        raise ValidationBusinessError("Endereço de carteira inválido.")

    if EVM_WALLET_RE.match(value):
        return value.lower()
    if BECH32_WALLET_RE.match(value):
        return value.lower()
    if BASE58_WALLET_RE.match(value):
        return value

    raise ValidationBusinessError(
        "Endereço de carteira inválido: formato não reconhecido (suporta EVM 0x..., Bech32 e Base58)."
    )


def normalize_record_value(record_type: str, raw_value: str) -> str:
    """Dispatch normalization according to the official record type."""
    if record_type == "domain":
        return normalize_domain(raw_value)
    if record_type == "link":
        return normalize_link(raw_value)
    if record_type == "message_code":
        return normalize_message_code(raw_value)
    if record_type == "wallet":
        return normalize_wallet(raw_value)
    raise ValidationBusinessError(f"Tipo de registro não suportado: {record_type}")
