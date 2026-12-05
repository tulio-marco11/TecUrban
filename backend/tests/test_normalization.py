"""Exhaustive unit tests for type-specific input normalization and rejection rules."""

from __future__ import annotations

import pytest

from app.core.exceptions import ValidationBusinessError
from app.services.normalization import (
    normalize_domain,
    normalize_link,
    normalize_message_code,
    normalize_record_value,
    normalize_wallet,
)


def test_domain_normalization_preserves_subdomains_and_handles_fqdn_dot() -> None:
    assert normalize_domain("  RI.Atlas-Invest.com.br. ") == "ri.atlas-invest.com.br"
    assert normalize_domain("portal.lina.com.br") != normalize_domain("lina.com.br")
    # Internationalized domain name (IDNA -> punycode ASCII)
    assert normalize_domain("ação.com.br").startswith("xn--")


@pytest.mark.parametrize(
    "bad_domain",
    [
        "",
        "   ",
        "localhost",
        ".lina.com.br",
        "lina..com.br",
        "lina.com.br..",
        "https://lina.com.br",
        "lina.com.br/path",
        "lina.com.br:443",
        "user@lina.com.br",
        "lina\\evil.com",
        "bad domain.com",
        "domain.123",
        "bad\x00domain.com",
    ],
)
def test_domain_rejects_malformed_inputs(bad_domain: str) -> None:
    with pytest.raises(ValidationBusinessError):
        normalize_domain(bad_domain)


def test_link_normalization_strips_default_ports_and_fragments_only() -> None:
    assert (
        normalize_link("HTTPS://Portal.Lina.com.br:443/Comunicados/2026?a=1#frag")
        == "https://portal.lina.com.br/Comunicados/2026?a=1"
    )
    assert (
        normalize_link("http://Portal.Lina.com.br:80")
        == "http://portal.lina.com.br/"
    )
    assert (
        normalize_link("https://portal.lina.com.br:8443/PathCase")
        == "https://portal.lina.com.br:8443/PathCase"
    )


@pytest.mark.parametrize(
    "bad_link",
    [
        "",
        "ftp://files.lina.com.br/doc.pdf",
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "https://user:pass@portal.lina.com.br/login",
        "https://portal.lina.com.br\\evil",
        "https://portal.lina.com.br/with space",
        "https://portal.lina.com.br:99999/badport",
        "https://portal.lina.com.br/\nheader",
    ],
)
def test_link_rejects_dangerous_and_malformed_urls(bad_link: str) -> None:
    with pytest.raises(ValidationBusinessError):
        normalize_link(bad_link)


def test_message_code_normalization() -> None:
    assert normalize_message_code("  atlas-com-2026/0042  ") == "ATLAS-COM-2026/0042"
    with pytest.raises(ValidationBusinessError):
        normalize_message_code("ab")
    with pytest.raises(ValidationBusinessError):
        normalize_message_code("CODE WITH SPACES")


def test_wallet_normalization_supports_evm_bech32_and_case_sensitive_base58() -> None:
    # EVM -> lowercase canonical
    assert (
        normalize_wallet("0x71C7656EC7ab88b098defB751B7401B5f6d8976F")
        == "0x71c7656ec7ab88b098defb751b7401b5f6d8976f"
    )
    # Bech32 -> lowercase canonical
    assert (
        normalize_wallet("BC1QW508D6QEJXTDG4Y5R3ZARVARY0C5XW7KV8F3T4")
        == "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4"
    )
    # Base58 (Solana) -> preserves exact case!
    sol_addr = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"
    assert normalize_wallet(sol_addr) == sol_addr

    with pytest.raises(ValidationBusinessError):
        normalize_wallet("0xINVALID_WALLET_ADDRESS")


def test_dispatch_rejects_unknown_record_type() -> None:
    with pytest.raises(ValidationBusinessError):
        normalize_record_value("unknown_type", "value")
