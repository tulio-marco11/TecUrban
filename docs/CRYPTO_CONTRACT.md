# LINA — Contrato Criptográfico e de Autenticidade (`CRYPTO_CONTRACT`)

**Versão do contrato:** `lina-record-v1`
**Algoritmo de assinatura:** `Ed25519` (RFC 8032)
**Responsabilidade:** Agente 3 — Segurança e Criptografia

---

## 1. Objetivo

Garantir que qualquer link, domínio, código de comunicado ou endereço de carteira cadastrado como oficial no LINA possua integridade e autenticidade verificáveis por assinatura digital assimétrica, impedindo que alterações não autorizadas em banco de dados (valor, status, validade, identificador, descrição ou versão) sejam aceitas como legítimas.

---

## 2. Estrutura de Registro Oficial e Assinatura

### 2.1. Campos do Registro (`official_records`)

| Campo | Tipo | Obrigatório | Observação |
| :--- | :--- | :--- | :--- |
| `id` | UUID (string lowercase) | Sim | Identificador único do registro |
| `record_type` | Enum (`link`, `domain`, `message_code`, `wallet`) | Sim | Tipo do registro oficial |
| `value` | Texto | Sim | Valor **normalizado** segundo as regras da Seção 4 |
| `description` | Texto (3..500 chars) | Sim | Descrição legível para o investidor |
| `status` | Enum (`active`, `revoked`) | Sim | Estado operacional do registro |
| `created_at` | Timestamp UTC | Sim | Data/hora de criação |
| `expires_at` | Timestamp UTC \| `null` | Não | Validade opcional |
| `version` | Inteiro >= 1 | Sim | Versão monotônica do registro |

### 2.2. Campos da Assinatura (`digital_signatures`)

| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | UUID | Identificador da assinatura |
| `record_id` | UUID (FK) | Referência a `official_records.id` |
| `record_version` | Inteiro >= 1 | Versão exata do registro coberta pela assinatura |
| `signature_format_version` | String | Versão do formato canônico (`lina-record-v1`) |
| `algorithm` | String | Algoritmo (`Ed25519`) |
| `signature` | Base64 (88 chars / 64 bytes) | Assinatura Ed25519 sobre os bytes canônicos |
| `public_key_id` | String | Identificador da chave pública confiável |
| `signed_at` | Timestamp UTC | Momento da geração da assinatura |

> **Regra de integridade de versão:** a verificação sempre exige uma assinatura cujo `record_version` seja exatamente igual a `official_records.version`. Ao revogar ou atualizar um registro, `version` deve ser incrementada e uma nova assinatura deve ser gerada sobre o novo estado.

---

## 3. Formato Canônico de Serialização (`lina-record-v1`)

Para evitar ambiguidades de ordem de chaves, fuso horário ou formatação JSON, a assinatura **Ed25519** é calculada sobre a sequência exata de bytes UTF-8:

```text
b"LINA-OFFICIAL-RECORD-V1\n" + canonical_json.encode("utf-8")
```

### 3.1. Objeto JSON Canônico

Todos os 10 campos abaixo são obrigatórios na serialização (com `expires_at` podendo ser `null`, mas a chave deve estar presente):

```json
{
  "created_at": "2026-12-03T21:00:00.000000Z",
  "description": "Portal oficial de RI (fictício)",
  "expires_at": "2027-12-03T21:00:00.000000Z",
  "format_version": "lina-record-v1",
  "id": "11111111-1111-4111-8111-111111111101",
  "public_key_id": "lina-demo-fictitious-2026-01",
  "record_type": "domain",
  "status": "active",
  "value": "ri.atlas-invest-ficticia.com.br",
  "version": 1
}
```

Regras de serialização (`app/services/signature.py`):
1. **Prefixo de separação de domínio:** `LINA-OFFICIAL-RECORD-V1\n` impede reutilização de assinaturas em outros contextos/protocolos.
2. **Ordenação determinística:** chaves ordenadas alfabeticamente (`sort_keys=True`).
3. **Sem espaços supérfluos:** `separators=(",", ":")` e `ensure_ascii=False`.
4. **Timestamps em UTC:** formato fixo `%Y-%m-%dT%H:%M:%S.%fZ`.
5. **UUID canônico:** lowercase padrão (`xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`).
6. **`public_key_id` dentro do payload assinado:** impede ataque de substituição de identificador de chave.
7. **Proteção integral:** qualquer modificação em `id`, `record_type`, `value`, `description`, `status`, `created_at`, `expires_at`, `version`, `format_version` ou `public_key_id` sem nova assinatura válida invalida a verificação.

---

## 4. Regras de Normalização por Tipo (`app/services/normalization.py`)

As normalizações garantem consistência sem alterar o significado do dado:

| Tipo | Normalizações aplicadas | Rejeições obrigatórias |
| :--- | :--- | :--- |
| `domain` | Trim de bordas; remoção de no máximo um `.` final (FQDN); IDNA para ASCII punycode; lowercase. **Subdomínios são preservados** (`ri.empresa.com` ≠ `empresa.com`). | Esquema (`http://`), caminho (`/`), porta (`:443`), query, fragmento, `@`, espaços/controles, domínio sem TLD válido. |
| `link` | Trim de bordas; esquema (`http`/`https`) e host em lowercase/IDNA; remoção apenas de porta padrão (`:80` em `http`, `:443` em `https`); caminho vazio normalizado para `/`. **Case de path e query é preservado**. | Esquemas não HTTP(S) (`javascript:`, `data:`, `ftp:`), credenciais embutidas (`user@host`), espaços/controles, barra invertida `\`, porta inválida. |
| `message_code` | Trim de bordas; normalização Unicode NFC; preservação de maiúsculas/minúsculas. | Comprimento < 3 ou > 128; espaços internos; caracteres de controle ou fora de `[A-Za-z0-9._:/-]`. |
| `wallet` | Trim de bordas; validação EVM (`^0x[0-9a-fA-F]{40}$`); conversão de all-lower / all-upper para **EIP-55 checksum** (Keccak-256). | Endereços sem `0x`, tamanho ≠ 42, não hexadecimais, ou **mixed-case com checksum EIP-55 inválido** (rejeitado, nunca corrigido silenciosamente). |

---

## 5. Classificação da Verificação Pública (`app/services/verification.py`)

### 5.1. Regra de Classificação

- **`OFICIAL`** (`is_official = true`, `status_code = "official"`):
  1. Registro encontrado para `(record_type, normalized_value)`;
  2. Existe assinatura correspondente a `record.version`;
  3. Assinatura Ed25519 válida usando chave pública ativa em `VerifierKeyStore`;
  4. `status == "active"`;
  5. `expires_at is null` ou `expires_at > now_utc`.

- **`NÃO RECONHECIDO`** (`is_official = false`):
  Qualquer falha nos passos acima, diferenciada internamente pelo enum `VerificationReason`:
  - `record_not_found` → `status_code: "not_found"`
  - `record_revoked` → `status_code: "revoked"`
  - `record_expired` → `status_code: "expired"`
  - `invalid_signature` / `missing_signature` / `untrusted_public_key` / `malformed_record_data` → `status_code: "unverified"`

> **Princípio de comunicação:** um registro desconhecido ou não verificado **nunca** é classificado automaticamente como "fraude", pois registros legítimos podem ainda não constar na base.

---

## 6. Gerenciamento e Segurança de Chaves (`app/core/keys.py`)

1. **Zero chave privada no banco de dados:** `digital_signatures` armazena apenas `signature` e `public_key_id`.
2. **Zero chave privada no frontend:** o frontend interage apenas com `/api/v1/verify` e opcionalmente consulta `/api/v1/keys/public`.
3. **Zero chave privada versionada no Git:** `.gitignore` bloqueia `.env`, `.env.*`, `*.pem`, `*.key`, `keys/`, `secrets/`.
4. **Separação de responsabilidades:**
   - `VerifierKeyStore` armazena exclusivamente `Ed25519PublicKey`. O serviço público `VerificationService` instancia `SignatureService(..., signing_provider=None)`.
   - `SigningKeyProvider` é uma interface isolada utilizada apenas pelo serviço administrativo `OfficialRecordRegistryService`.
5. **Integração futura com Secret Manager / KMS:** implementar a classe abstrata `SecretManagerSigningProvider` delegando `sign(payload: bytes)` para AWS KMS, GCP Cloud KMS, Azure Key Vault ou HashiCorp Vault sem alterar `SignatureService` nem `VerificationService`.
6. **Ambiente de desenvolvimento:** quando `LINA_ALLOW_EPHEMERAL_DEV_KEYS=true` (proibido em `ENVIRONMENT=production`), chaves fictícias efêmeras são geradas apenas em memória para testes locais.

---

## 7. Contrato de Integração com o Backend e Autenticação

Caso outro agente de backend esteja mantendo `main.py` ou `routes/auth.py`:

- **Módulos sob responsabilidade de Criptografia/Segurança:**
  - `backend/app/core/keys.py`
  - `backend/app/services/normalization.py`
  - `backend/app/services/signature.py`
  - `backend/app/services/verification.py`
  - `backend/app/schemas/records.py`
  - `backend/app/routes/verification.py`
- **Endpoints públicos (sem autenticação, somente leitura e verificação):**
  - `POST /api/v1/verify`
  - `GET /api/v1/verify?record_type=...&value=...`
  - `GET /api/v1/verify/{record_id}`
  - `GET /api/v1/keys/public`
- **Endpoints administrativos (exigem proteção RBAC do módulo `auth` antes de produção):**
  - `POST /api/v1/records` (criar e assinar registro oficial)
  - `POST /api/v1/records/{record_id}/revoke` (revogar e re-assinar nova versão)
  - *Alteração mínima recomendada ao integrar `auth.py`:* adicionar `dependencies=[Depends(require_admin_user)]` nessas duas rotas administrativas e registrar ações na tabela `audit_logs`.
- **Variáveis de ambiente esperadas (`backend/.env.example`):**
  - `DATABASE_URL`
  - `LINA_TRUSTED_PUBLIC_KEYS_JSON`
  - `LINA_SIGNING_KEY_ID`
  - `LINA_SIGNING_PRIVATE_KEY_PEM` ou `LINA_SIGNING_PRIVATE_KEY_PATH` (somente no serviço autorizado a assinar)

---

## 8. Exemplos Fictícios

Exemplos completos e assinados com chave fictícia de desenvolvimento estão disponíveis em [`docs/examples/fictitious_records.json`](examples/fictitious_records.json) e podem ser regenerados via:

```powershell
.\backend\venv\Scripts\python.exe backend\scripts\generate_example_records.py
```
