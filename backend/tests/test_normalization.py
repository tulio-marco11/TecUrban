"""Tests for type-specific normalization and validation."""

from __future__ import annotations

import pytest

from app.services.normalization import (
    NormalizationError,
    RecordType,
    normalize_domain,
    normalize_link,
    normalize_message_code,
    normalize_record_value,
    normalize_wallet,
    to_eip55_checksum,
)


def test_normalize_domain_preserves_subdomain_and_lowercases() -> None:
    assert normalize_domain("  RI.Empresa-Exemplo.COM.BR.  ") == "ri.empresa-exemplo.com.br"
    assert normalize_domain("empresa.com") != normalize_domain("ri.empresa.com")


@pytest.mark.parametrize(
    "bad_domain",
    [
        "",
        "   ",
        "https://empresa.com",
        "empresa.com/login",
        "empresa.com:443",
        "user@empresa.com",
        "localhost",
        "-empresa.com",
        "empresa..com",
        "empresa.123",
    ],
)
def test_normalize_domain_rejects_invalid_inputs(bad_domain: str) -> None:
    with pytest.raises(NormalizationError):
        normalize_domain(bad_domain)


def test_normalize_link_preserves_path_case_and_query() -> None:
    assert (
        normalize_link("  HTTPS://RI.Empresa.COM.BR:443/Comunicados/FatoRelevante?id=AbC123  ")
        == "https://ri.empresa.com.br/Comunicados/FatoRelevante?id=AbC123"
    )
    assert normalize_link("http://example.com:80") == "http://example.com/"
    assert normalize_link("https://example.com:8443/api") == "https://example.com:8443/api"


@pytest.mark.parametrize(
    "bad_link",
    [
        "",
        "empresa.com/caminho",
        "javascript:alert(1)",
        "ftp://files.empresa.com/doc.pdf",
        "https://empresa.com@evil.com/phishing",
        "https://empresa.com/space here",
        "https://empresa.com\\evil",
    ],
)
def test_normalize_link_rejects_dangerous_or_invalid_urls(bad_link: str) -> None:
    with pytest.raises(NormalizationError):
        normalize_link(bad_link)


def test_normalize_message_code_preserves_case() -> None:
    assert normalize_message_code("  COM-2026-001_AbC  ") == "COM-2026-001_AbC"


@pytest.mark.parametrize("bad_code", ["", "AB", "COM 2026 001", "COM\n2026", "COM$2026"])
def test_normalize_message_code_rejects_invalid_codes(bad_code: str) -> None:
    with pytest.raises(NormalizationError):
        normalize_message_code(bad_code)


def test_normalize_wallet_eip55_checksum() -> None:
    # Standard Vitalik EIP-55 test vector
    valid_checksum = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"
    all_lower = valid_checksum.lower()
    all_upper = "0x" + valid_checksum[2:].upper()

    assert to_eip55_checksum(all_lower) == valid_checksum
    assert normalize_wallet(valid_checksum) == valid_checksum
    assert normalize_wallet(all_lower) == valid_checksum
    assert normalize_wallet(all_upper) == valid_checksum

    # Flip one letter case to break EIP-55 checksum -> MUST be rejected
    corrupted_mixed = "0xD8dA6BF26964aF9D7eEd9e03E53415D37aA96045"
    with pytest.raises(NormalizationError):
        normalize_wallet(corrupted_mixed)


@pytest.mark.parametrize(
    "bad_wallet",
    [
        "",
        "d8dA6BF26964aF9D7eEd9e03E53415D37aA96045",
        "0x1234",
        "0x" + "g" * 40,
    ],
)
def test_normalize_wallet_rejects_invalid_format(bad_wallet: str) -> None:
    with pytest.raises(NormalizationError):
        normalize_wallet(bad_wallet)


def test_normalize_record_value_rejects_invalid_record_type() -> None:
    with pytest.raises(NormalizationError):
        normalize_record_value("pix_key", "123456")

    assert normalize_record_value(RecordType.DOMAIN, "LINA.org.br") == "lina.org.br"
