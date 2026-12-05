# LINA — Contrato Criptográfico e de Autenticidade (`CRYPTO_CONTRACT.md`)

**Versão do formato canônico:** `lina-record-v1`  
**Algoritmo de assinatura:** `Ed25519` (RFC 8032)  
**Integração:** Agente 3 (`seguranca_criptografia`) + Agente 1 (`backend`)

---

## 1. Objetivo

Garantir que qualquer link, domínio, código de comunicado ou endereço de carteira cadastrado como oficial no LINA possua integridade e autenticidade verificáveis por assinatura digital assimétrica, impedindo que alterações diretas no PostgreSQL (em `normalized_value`, `description`, `status`, `created_at`, `expires_at`, `version` ou `public_key_id`) sejam aceitas como legítimas.

---

## 2. Separação de Chaves (`backend/app/core/keys.py`)

- **`VerifierKeyStore` (somente chaves públicas):** usado pela verificação pública (`POST /api/v1/verify`) e por `GET /api/v1/public-key`. Nunca armazena nem acessa chaves privadas.
- **`SigningKeyProvider` (interface abstrata de assinatura):**
  - `LocalEd25519SigningProvider`: carrega a chave privada Ed25519 de variável de ambiente protegida (`SIGNING_PRIVATE_KEY_PEM`) ou arquivo externo fora do Git (`SIGNING_PRIVATE_KEY_FILE`).
  - `SecretManagerSigningProvider`: ponto de extensão preparado para AWS KMS, GCP KMS ou HashiCorp Vault.
- **Rotação de chaves:** chaves públicas anteriores podem ser declaradas em `TRUSTED_PUBLIC_KEYS_JSON` (`{"key_id": "PEM..."}`) para manter verificáveis assinaturas históricas sem expor chaves antigas de assinatura.

---

## 3. Formato Canônico de Serialização (`lina-record-v1`)

A assinatura Ed25519 (64 bytes, codificada em Base64) é calculada sobre bytes UTF-8 com **prefixo de separação de domínio**:

```text
b"LINA-OFFICIAL-RECORD-V1\n" + canonical_json.encode("utf-8")
```

### Campos cobertos pelo JSON Canônico (`backend/app/services/signature.py`)

```json
{
  "created_at": "2026-12-03T21:00:00.000000Z",
  "description": "Aurora Digital Assets — Domínio oficial",
  "expires_at": null,
  "format_version": "lina-record-v1",
  "id": "11111111-1111-4111-8111-111111111101",
  "normalized_value": "aurora.finance",
  "public_key_id": "lina-ed25519-v1",
  "record_type": "domain",
  "status": "active",
  "version": 1
}
```

Regras determinísticas:
1. Prefixo `LINA-OFFICIAL-RECORD-V1\n` impede replay de assinaturas entre protocolos.
2. Chaves ordenadas alfabeticamente (`sort_keys=True`), sem espaços extras (`separators=(",", ":")`), UTF-8 (`ensure_ascii=False`).
3. Timestamps normalizados em UTC no formato `%Y-%m-%dT%H:%M:%S.%fZ`.
4. `public_key_id` incluso no payload assinado (impede substituição de identificador de chave).
5. `payload_hash` armazenado em `digital_signatures` corresponde ao SHA-256 hex dos bytes com prefixo de domínio.

---

## 4. Regras de Normalização (`backend/app/services/normalization.py`)

| Tipo | Normalização | Rejeições obrigatórias |
| :--- | :--- | :--- |
| `domain` | Trim; remove no máximo 1 `.` final; IDNA ASCII; lowercase; **preserva subdomínios**. | Esquema, `/`, `?`, `#`, `@`, `:`, `\`, `..`, ponto inicial, espaços/controles, TLD inválido. |
| `link` | Trim; esquema (`http`/`https`) e host em lowercase/IDNA; remove portas padrão (`:80`, `:443`) e fragmentos (`#...`); preserva caixa do path e query string. | Esquemas fora de `http`/`https`, `\`, credenciais embutidas (`user:pass@`), espaços/controles, porta inválida. |
| `message_code` | Normalização Unicode NFC, trim, uppercase. | Menos de 3 ou mais de 128 chars, espaços/controles ou caracteres fora de `[A-Z0-9._:/-]`. |
| `wallet` | EVM (`0x` + 40 hex) → lowercase; Bech32 (`bc1`/`tb1`) → lowercase; Base58 (Solana/BTC legado) → **caixa preservada**. | Comprimento/alfabeto inválido, espaços ou caracteres de controle. |

---

## 5. Critérios de Decisão no `LINA Verify`

1. Normaliza entrada `(record_type, value)`.
2. Busca registro correspondente no PostgreSQL (priorizando `status = 'active'`).
3. Sem correspondência → `status = "unrecognized"`, `reason_code = "not_found"` (com aviso explícito de que não implica fraude).
4. `status == "revoked"` → `status = "unrecognized"`, `reason_code = "revoked"`.
5. `expires_at <= now()` → `status = "unrecognized"`, `reason_code = "expired"`.
6. Reconstrói o payload canônico a partir das colunas vivas do banco, verifica igualdade com `canonical_payload`, confere `record_version == record.version`, valida `payload_hash` e valida assinatura Ed25519 contra `VerifierKeyStore`:
   - Válida → `status = "official"`, `label = "Oficial"`, `reason_code = "verified_official"`.
   - Falha em qualquer etapa (fail-closed) → `status = "unrecognized"`, `reason_code = "signature_invalid"`.

Exemplos fictícios assinados estão em [examples/fictitious_records.json](examples/fictitious_records.json).
