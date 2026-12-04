"""Type-specific validation and canonical normalization for LINA official records.

Rules:
- Avoid normalizations that alter semantic meaning.
- Validate domains, URLs (links), message codes, and EVM wallet addresses strictly.
- EVM wallets use Keccak-256 EIP-55 checksum validation and canonical formatting.
"""

from __future__ import annotations

import re
import unicodedata
from enum import Enum
from urllib.parse import urlsplit, urlunsplit

from Crypto.Hash import keccak


class RecordType(str, Enum):
    """Supported official record types in LINA."""

    LINK = "link"
    DOMAIN = "domain"
    MESSAGE_CODE = "message_code"
    WALLET = "wallet"


class NormalizationError(ValueError):
    """Raised when a record value fails type-specific validation or normalization."""


_DOMAIN_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_MESSAGE_CODE_RE = re.compile(r"^[A-Za-z0-9._:/-]{3,128}$")
_EVM_WALLET_RE = re.compile(r"^0x([0-9a-fA-F]{40})$")


def _has_control_or_whitespace(value: str) -> bool:
    return any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value)


def normalize_domain(raw_value: str) -> str:
    """Validate and canonicalize a DNS domain name without stripping subdomains."""
    if not isinstance(raw_value, str):
        raise NormalizationError("Domain value must be a string.")

    candidate = raw_value.strip()
    if not candidate:
        raise NormalizationError("Domain cannot be empty.")
    if _has_control_or_whitespace(candidate):
        raise NormalizationError("Domain cannot contain whitespace or control characters.")
    if any(token in candidate for token in ("://", "/", "?", "#", "@", ":", "\\")):
        raise NormalizationError(
            "Domain must not contain scheme, path, query, fragment, userinfo, or port."
        )

    # Allow at most one trailing FQDN root dot, never leading dots or double dots
    if candidate.endswith("."):
        candidate = candidate[:-1]
    if not candidate or candidate.startswith(".") or ".." in candidate:
        raise NormalizationError("Invalid dot placement in domain.")

    try:
        ascii_domain = candidate.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise NormalizationError("Invalid internationalized domain name (IDN).") from exc

    if len(ascii_domain) > 253:
        raise NormalizationError("Domain exceeds maximum length of 253 characters.")

    labels = ascii_domain.split(".")
    if len(labels) < 2:
        raise NormalizationError("Domain must include at least a name and TLD (e.g. empresa.com.br).")

    for label in labels:
        if not _DOMAIN_LABEL_RE.match(label):
            raise NormalizationError(f"Invalid domain label: {label!r}")

    tld = labels[-1]
    if tld.isdigit() or len(tld) < 2:
        raise NormalizationError("Domain TLD is invalid.")

    return ascii_domain


def normalize_link(raw_value: str) -> str:
    """Validate and canonicalize an HTTP/HTTPS URL without altering path/query meaning."""
    if not isinstance(raw_value, str):
        raise NormalizationError("Link value must be a string.")

    candidate = raw_value.strip()
    if not candidate:
        raise NormalizationError("Link cannot be empty.")
    if _has_control_or_whitespace(candidate):
        raise NormalizationError("Link cannot contain whitespace or control characters.")
    if "\\" in candidate:
        raise NormalizationError("Link cannot contain backslashes.")

    parsed = urlsplit(candidate)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise NormalizationError("Link scheme must be explicitly 'http' or 'https'.")

    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise NormalizationError("Link must not contain embedded userinfo credentials.")

    if not parsed.hostname:
        raise NormalizationError("Link must include a valid host.")

    canonical_host = normalize_domain(parsed.hostname)

    try:
        port = parsed.port
    except ValueError as exc:
        raise NormalizationError("Link contains an invalid port number.") from exc

    if port is not None and not (1 <= port <= 65535):
        raise NormalizationError("Link port must be between 1 and 65535.")

    is_default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    netloc = canonical_host if (port is None or is_default_port) else f"{canonical_host}:{port}"

    # Normalize empty root path to "/" while preserving exact path case and trailing slashes elsewhere
    path = parsed.path if parsed.path else "/"

    return urlunsplit((scheme, netloc, path, parsed.query, parsed.fragment))


def normalize_message_code(raw_value: str) -> str:
    """Validate and canonicalize an official communication/message code."""
    if not isinstance(raw_value, str):
        raise NormalizationError("Message code value must be a string.")

    candidate = unicodedata.normalize("NFC", raw_value.strip())
    if not candidate:
        raise NormalizationError("Message code cannot be empty.")
    if _has_control_or_whitespace(candidate):
        raise NormalizationError("Message code cannot contain whitespace or control characters.")
    if not _MESSAGE_CODE_RE.match(candidate):
        raise NormalizationError(
            "Message code must be 3-128 characters using letters, digits, or . _ : / -"
        )
    return candidate


def to_eip55_checksum(address: str) -> str:
    """Compute the canonical EIP-55 checksummed EVM address."""
    hex_body = address[2:].lower()
    keccak_hash = keccak.new(digest_bits=256)
    keccak_hash.update(hex_body.encode("ascii"))
    digest_hex = keccak_hash.hexdigest()

    checksummed_chars = []
    for idx, ch in enumerate(hex_body):
        if ch in "0123456789":
            checksummed_chars.append(ch)
        elif int(digest_hex[idx], 16) >= 8:
            checksummed_chars.append(ch.upper())
        else:
            checksummed_chars.append(ch.lower())
    return "0x" + "".join(checksummed_chars)


def normalize_wallet(raw_value: str) -> str:
    """Validate an EVM wallet address and enforce EIP-55 checksum on mixed-case inputs."""
    if not isinstance(raw_value, str):
        raise NormalizationError("Wallet value must be a string.")

    candidate = raw_value.strip()
    if not candidate:
        raise NormalizationError("Wallet address cannot be empty.")
    if _has_control_or_whitespace(candidate):
        raise NormalizationError("Wallet address cannot contain whitespace or control characters.")

    match = _EVM_WALLET_RE.match(candidate)
    if not match:
        raise NormalizationError(
            "Invalid EVM wallet address format. Expected '0x' followed by 40 hex characters."
        )

    hex_part = match.group(1)
    canonical = to_eip55_checksum("0x" + hex_part)

    is_all_lower = hex_part == hex_part.lower()
    is_all_upper = hex_part == hex_part.upper()
    if not is_all_lower and not is_all_upper and candidate != canonical:
        raise NormalizationError("Invalid EIP-55 checksum in mixed-case wallet address.")

    return canonical


def normalize_record_value(record_type: RecordType | str, raw_value: str) -> str:
    """Dispatch normalization according to the official record type."""
    try:
        resolved_type = record_type if isinstance(record_type, RecordType) else RecordType(record_type)
    except ValueError as exc:
        raise NormalizationError(f"Unsupported record_type: {record_type!r}") from exc

    if resolved_type == RecordType.DOMAIN:
        return normalize_domain(raw_value)
    if resolved_type == RecordType.LINK:
        return normalize_link(raw_value)
    if resolved_type == RecordType.MESSAGE_CODE:
        return normalize_message_code(raw_value)
    if resolved_type == RecordType.WALLET:
        return normalize_wallet(raw_value)

    raise NormalizationError(f"Unsupported record_type: {record_type!r}")
