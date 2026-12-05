# LINA — Contrato de Integração do Backend (`BACKEND_CONTRACT.md`)

Este documento define a interface oficial da API do backend do **LINA (MVP)** para integração segura e desacoplada dos demais módulos do time:

- **Frontend (`frontend`)**: React + TypeScript (página pública **LINA Verify** e painel administrativo).
- **Segurança & Criptografia (`seguranca_criptografia`)**: assinatura digital, rotação de chaves e auditoria.
- **Testes & Documentação (`testes_doc`)**: validação automatizada e documentação de QA.

> **Importante:** O frontend e módulos externos **nunca** devem acessar o PostgreSQL diretamente. Toda comunicação ocorre via HTTP/JSON através desta API.

---

## 1. Informações Gerais

| Item | Valor |
| --- | --- |
| **Base URL (local)** | `http://127.0.0.1:8000` |
| **Prefixo versionado** | `/api/v1` |
| **Swagger UI (interativo)** | `http://127.0.0.1:8000/docs` |
| **ReDoc** | `http://127.0.0.1:8000/redoc` |
| **OpenAPI Schema (JSON)** | `http://127.0.0.1:8000/openapi.json` |
| **Content-Type** | `application/json; charset=utf-8` |
| **Formato de datas** | ISO 8601 em UTC (`YYYY-MM-DDTHH:MM:SS.ffffffZ`) |
| **Identificadores** | UUID v4 |

---

## 2. Autenticação e Autorização (RBAC)

Endpoints protegidos exigem o cabeçalho HTTP:

```http
Authorization: Bearer <access_token>
```

- Tokens são emitidos em `POST /api/v1/auth/login` no formato **JWT (HS256)**.
- Senhas são armazenadas exclusivamente como hash **Argon2id** (`argon2-cffi`).
- A autorização é sempre validada no backend por papel (`role`).

### Matriz de Perfis (RBAC)

| Perfil (`role`) | LINA Verify público | Consultar registros e incidentes | Cadastrar registros / criar e atualizar incidentes | Revogar registros / contenção em incidentes | Consultar `audit-logs` | Gerenciar usuários |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Público (sem token)** | Sim | Não | Não | Não | Não | Não |
| `viewer` | Sim | Sim | Não | Não | Não | Não |
| `operator` | Sim | Sim | Sim | Não | Não | Não |
| `security` | Sim | Sim | Sim | Sim | Sim | Não |
| `admin` | Sim | Sim | Sim | Sim | Sim | Sim |

---

## 3. Envelope Padronizado de Erros

Todos os erros da API retornam o seguinte contrato JSON, sem expor stack traces, SQL ou segredos internos:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Mensagem clara e segura em português.",
    "details": []
  }
}
```

### Códigos HTTP e de Erro

| HTTP | `error.code` | Quando ocorre |
| --- | --- | --- |
| `400` | `BAD_REQUEST` | Requisição malformada |
| `401` | `UNAUTHORIZED` | Token ausente, inválido, expirado ou credenciais incorretas |
| `403` | `FORBIDDEN` | Usuário autenticado sem permissão (`role`) para a operação |
| `404` | `NOT_FOUND` | Recurso não encontrado |
| `409` | `CONFLICT` | Registro ativo duplicado, e-mail já existente ou registro já revogado |
| `422` | `VALIDATION_ERROR` | Falha de validação de entrada ou normalização (inclui `details` por campo) |
| `429` | `RATE_LIMIT_EXCEEDED` | Limite de requisições atingido (inclui cabeçalho `Retry-After`) |
| `500` | `INTERNAL_SERVER_ERROR` | Erro interno inesperado (sem exposição de detalhes internos) |
| `503` | `SIGNING_KEY_UNAVAILABLE` / `PUBLIC_KEY_UNAVAILABLE` | Serviço criptográfico indisponível ou banco desconectado no `/health` |

---

## 4. Limites de Taxa (Rate Limit) e CORS

- **`POST /api/v1/verify`**: padrão `60 requisições / 60s` por IP (`RATE_LIMIT_VERIFY_REQUESTS`).
- **`POST /api/v1/auth/login`**: padrão `15 requisições / 60s` por IP (`RATE_LIMIT_AUTH_REQUESTS`).
- **CORS**: restrito às origens configuradas em `CORS_ORIGINS` (padrão local Vite: `http://localhost:5173,http://127.0.0.1:5173`).

---

## 5. Catálogo de Endpoints

### 5.1. Infraestrutura

#### `GET /health`
- **Auth:** Público
- **Descrição:** Verifica se a API está ativa e se a conexão real com PostgreSQL (`SELECT 1`) está operacional.
- **Resposta `200 OK`** (ou `503 Service Unavailable` se o banco estiver indisponível):

```json
{
  "status": "ok",
  "service": "LINA API",
  "version": "0.1.0",
  "environment": "development",
  "database": "connected",
  "timestamp": "2026-12-04T00:56:02.814574Z"
}
```

#### `GET /api/v1/public-key`
- **Auth:** Público
- **Descrição:** Retorna a chave pública confiável (Ed25519 em PEM) usada para verificação independente das assinaturas dos registros oficiais.
- **Resposta `200 OK`**:

```json
{
  "public_key_id": "lina-ed25519-v1",
  "algorithm": "Ed25519",
  "public_key_pem": "-----BEGIN PUBLIC KEY-----\n...\n-----END PUBLIC KEY-----\n"
}
```

---

### 5.2. Autenticação e Usuários

#### `POST /api/v1/auth/login`
- **Auth:** Público (com rate limit)
- **Body:**

```json
{
  "email": "admin@lina.com.br",
  "password": "StrongPassword123!"
}
```

- **Resposta `200 OK`**:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Administrador LINA",
    "email": "admin@lina.com.br",
    "role": "admin",
    "is_active": true,
    "created_at": "2026-12-04T00:00:00Z",
    "updated_at": "2026-12-04T00:00:00Z"
  }
}
```

- **Erros:** `401 UNAUTHORIZED`, `422 VALIDATION_ERROR`, `429 RATE_LIMIT_EXCEEDED`.

#### `GET /api/v1/auth/me`
- **Auth:** Bearer JWT (qualquer perfil ativo)
- **Resposta `200 OK`**: objeto `UserResponse`.

#### `POST /api/v1/auth/users`
- **Auth:** Bearer JWT (`admin`)
- **Body:**

```json
{
  "name": "Analista de Segurança",
  "email": "security@lina.com.br",
  "password": "StrongPassword123!",
  "role": "security"
}
```

- **Regras de senha:** mínimo 10 caracteres, contendo ao menos 1 letra maiúscula, 1 minúscula e 1 dígito.
- **Resposta `201 Created`**: `UserResponse`.
- **Erros:** `401`, `403`, `409 CONFLICT`, `422 VALIDATION_ERROR`.

#### `GET /api/v1/auth/users`
- **Auth:** Bearer JWT (`admin`)
- **Query Params:** `limit` (1..200, padrão 50), `offset` (>=0, padrão 0)
- **Resposta `200 OK`**: `UserResponse[]`.

#### `PATCH /api/v1/auth/users/{user_id}`
- **Auth:** Bearer JWT (`admin`)
- **Body (campos opcionais):** `{ "name": "...", "role": "security", "is_active": true }`
- **Proteção:** o administrador não pode desativar ou remover o próprio papel `admin`.
- **Resposta `200 OK`**: `UserResponse`.

---

### 5.3. LINA Verify (Público e Gestão de Registros Oficiais)

#### `POST /api/v1/verify`
- **Auth:** Público (com rate limit)
- **Descrição:** Verifica se um `link`, `domain`, `message_code` ou `wallet` consta na base oficial, está ativo, dentro da validade e possui assinatura digital Ed25519 válida sobre o payload canônico.
- **Body:**

```json
{
  "record_type": "wallet",
  "value": "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"
}
```

- **Resposta `200 OK` (quando oficial):**

```json
{
  "status": "official",
  "label": "Oficial",
  "reason_code": "verified_official",
  "message": "Registro oficial válido, ativo e com assinatura digital verificada.",
  "disclaimer": "Registro confirmado na base oficial da LINA com assinatura digital válida. Sempre confira o contexto completo da comunicação antes de realizar transações.",
  "normalized_value": "0x742d35cc6634c0532925a3b844bc454e4438f44e",
  "checked_at": "2026-12-04T01:00:00Z",
  "record": {
    "id": "550e8400-e29b-41d4-a716-446655440001",
    "record_type": "wallet",
    "value": "0x742d35Cc6634C0532925a3b844Bc454e4438f44e",
    "normalized_value": "0x742d35cc6634c0532925a3b844bc454e4438f44e",
    "description": "Carteira institucional de custódia",
    "status": "active",
    "version": 1,
    "created_at": "2026-12-04T00:10:00Z",
    "expires_at": null,
    "revoked_at": null
  },
  "signature": {
    "verified": true,
    "algorithm": "Ed25519",
    "public_key_id": "lina-ed25519-v1",
    "signed_at": "2026-12-04T00:10:00Z",
    "payload_hash": "a3f1..."
  }
}
```

- **Valores possíveis de `status` e `reason_code`:**
  - `status: "official"` (`label: "Oficial"`): `verified_official`
  - `status: "unrecognized"` (`label: "Não reconhecido"`): `not_found`, `revoked`, `expired`, `signature_invalid`
- **Semântica obrigatória para o Frontend:** Nunca rotular `not_found` como "Fraude". Exibir sempre o campo `disclaimer` retornado pela API. Para `reason_code: "revoked"`, destacar visualmente que o item foi revogado.

#### `POST /api/v1/records`
- **Auth:** Bearer JWT (`admin`, `security`, `operator`)
- **Body:**

```json
{
  "record_type": "domain",
  "value": "portal.lina.com.br",
  "description": "Domínio oficial do portal do investidor",
  "expires_at": null
}
```

- **Resposta `201 Created`**: `OfficialRecordResponse` (inclui `latest_signature`).
- **Erros:** `401`, `403`, `409 CONFLICT` (já existe registro ativo com o mesmo tipo e valor normalizado), `422 VALIDATION_ERROR`.

#### `GET /api/v1/records`
- **Auth:** Bearer JWT (`admin`, `security`, `operator`, `viewer`)
- **Query Params:**
  - `record_type`: `link` | `domain` | `message_code` | `wallet` (opcional)
  - `status`: `active` | `revoked` (opcional)
  - `search`: texto parcial em `normalized_value` ou `description` (opcional)
  - `limit` (1..200, padrão 50), `offset` (>=0, padrão 0)
- **Resposta `200 OK`**: `{ "items": OfficialRecordResponse[], "total": int, "limit": int, "offset": int }`.

#### `GET /api/v1/records/{record_id}`
- **Auth:** Bearer JWT (`admin`, `security`, `operator`, `viewer`)
- **Resposta `200 OK`**: `OfficialRecordResponse`.

#### `POST /api/v1/records/{record_id}/revoke`
- **Auth:** Bearer JWT (`admin`, `security`)
- **Body:**

```json
{
  "reason": "Link comprometido reportado em campanha de phishing"
}
```

- **Comportamento:** Marca `status = "revoked"`, incrementa `version`, gera novo `canonical_payload` assinado digitalmente para a versão revogada e grava `AuditLog(action="RECORD_REVOKED")`.
- **Resposta `200 OK`**: `OfficialRecordResponse`.
- **Erros:** `401`, `403`, `404`, `409 CONFLICT` (já revogado).

---

### 5.4. Protocolo de Resposta a Incidentes (0–30 min)

#### `POST /api/v1/incidents`
- **Auth:** Bearer JWT (`admin`, `security`, `operator`; se `revoke_affected_record: true`, exige `admin` ou `security`)
- **Body:**

```json
{
  "title": "Suspeita de comprometimento do link de oferta",
  "description": "Reportado redirecionamento indevido no link institucional.",
  "severity": "critical",
  "response_phase": "0_5_triage",
  "affected_record_id": "550e8400-e29b-41d4-a716-446655440001",
  "revoke_affected_record": true,
  "revocation_reason": "Contenção imediata conforme protocolo 10-15 min"
}
```

- **Valores válidos:**
  - `severity`: `low` | `medium` | `high` | `critical`
  - `status`: `open` | `investigating` | `contained` | `resolved` | `closed`
  - `response_phase`: `0_5_triage` | `5_10_validation` | `10_15_containment` | `15_20_communication` | `20_30_monitoring` | `post_incident`
- **Resposta `201 Created`**: `IncidentResponse`.

#### `GET /api/v1/incidents`
- **Auth:** Bearer JWT (`admin`, `security`, `operator`, `viewer`)
- **Query Params:** `severity`, `status`, `limit`, `offset`.
- **Resposta `200 OK`**: `{ "items": IncidentResponse[], "total": int, "limit": int, "offset": int }`.

#### `GET /api/v1/incidents/{incident_id}`
- **Auth:** Bearer JWT (`admin`, `security`, `operator`, `viewer`)
- **Resposta `200 OK`**: `IncidentResponse`.

#### `PATCH /api/v1/incidents/{incident_id}`
- **Auth:** Bearer JWT (`admin`, `security`, `operator`)
- **Body (opcionais):** `{ "title", "description", "severity", "status", "response_phase" }`.
- **Resposta `200 OK`**: `IncidentResponse` (preenche `resolved_at` automaticamente ao transitar para `resolved` ou `closed`).

---

### 5.5. Auditoria Administrativa

#### `GET /api/v1/audit-logs`
- **Auth:** Bearer JWT (`admin`, `security`)
- **Query Params:** `action`, `resource`, `limit`, `offset`.
- **Ações registradas:** `LOGIN_SUCCESS`, `LOGIN_FAILED`, `USER_CREATED`, `USER_UPDATED`, `RECORD_CREATED`, `RECORD_REVOKED`, `INCIDENT_CREATED`, `INCIDENT_UPDATED`.
- **Resposta `200 OK`**: `{ "items": AuditLogResponse[], "total": int, "limit": int, "offset": int }`.

---

## 6. Modelos de Dados (PostgreSQL — `lina_db`)

Gerenciados exclusivamente por migrações **Alembic** (`backend/alembic/versions/`):

1. **`users`**: `id (UUID PK)`, `name`, `email (UNIQUE)`, `password_hash (Argon2id)`, `role (CHECK)`, `is_active`, `created_at`, `updated_at`.
2. **`official_records`**: `id (UUID PK)`, `record_type (CHECK)`, `value`, `normalized_value`, `description`, `status (CHECK)`, `version (CHECK >= 1)`, `canonical_payload`, `created_by (FK users)`, `created_at`, `updated_at`, `expires_at`, `revoked_at`, `revocation_reason`.
   - Índice único parcial `uq_official_records_active_type_normalized` em `(record_type, normalized_value) WHERE status = 'active'` — evita duplicatas ativas enquanto permite reemissão após revogação.
3. **`digital_signatures`**: `id (UUID PK)`, `record_id (FK official_records CASCADE)`, `record_version`, `algorithm`, `signature (base64)`, `public_key_id`, `payload_hash (SHA-256 hex)`, `signed_at`.
4. **`incidents`**: `id (UUID PK)`, `title`, `description`, `severity (CHECK)`, `status (CHECK)`, `response_phase (CHECK)`, `affected_record_id (FK official_records)`, `created_by (FK users)`, `created_at`, `updated_at`, `resolved_at`.
5. **`audit_logs`**: `id (UUID PK)`, `user_id (FK users)`, `action`, `resource`, `details (JSONB)`, `ip_address`, `created_at`.

---

## 7. Regras de Normalização e Assinatura Canônica (Integração `seguranca_criptografia`)

### Normalização (`backend/app/services/normalization.py`)
- **`domain`**: remove espaços e ponto final, converte para minúsculas ASCII/IDNA, rejeita protocolo (`://`), barras, portas ou credenciais.
- **`link`**: exige `http` ou `https`, rejeita credenciais (`user:pass@`), normaliza esquema e host para minúsculas, remove portas padrão (`:80`, `:443`) e fragmentos (`#...`), preserva caminho e query string.
- **`message_code`**: remove espaços nas bordas, converte para maiúsculas, exige `[A-Z0-9][A-Z0-9._:-]{2,127}`.
- **`wallet`**:
  - EVM (`0x` + 40 hex): normalizado para minúsculas.
  - Bech32 (`bc1`/`tb1`): normalizado para minúsculas.
  - Base58 (Solana / BTC legado): **preserva caixa exata** para evitar colisões.

### Payload Canônico Assinado (`backend/app/services/signature.py`)
JSON determinístico (`sort_keys=True`, `separators=(",", ":")`, UTF-8):

```json
{"expires_at":null,"id":"<uuid>","normalized_value":"<value>","record_type":"<type>","status":"active","version":1}
```

- **Payload Canônico (`lina-record-v1`):** veja a especificação completa com prefixo de domínio `LINA-OFFICIAL-RECORD-V1\n` e separação `SigningKeyProvider` / `VerifierKeyStore` em [CRYPTO_CONTRACT.md](CRYPTO_CONTRACT.md).
- **Algoritmo padrão:** `Ed25519` (`cryptography`).
- **Armazenamento da chave privada:** nunca no banco nem no Git; carregada apenas via `SIGNING_PRIVATE_KEY_PEM` ou `SIGNING_PRIVATE_KEY_FILE`.
- **Rotação de chaves:** chaves públicas antigas podem ser declaradas em `TRUSTED_PUBLIC_KEYS_JSON` (`{"key_id": "PEM"}`) mantendo a verificação de registros históricos.
- **Extensão:** `SignatureService` utiliza `VerifierKeyStore` e `SigningKeyProvider` (`backend/app/core/keys.py`), mantendo o ponto de extensão `SecretManagerSigningProvider` para KMS/Vault.

---

## 8. Instruções Rápidas para Integração do Frontend

1. Configure a variável de ambiente no frontend:
   ```env
   VITE_API_BASE_URL=http://127.0.0.1:8000
   ```
2. Para a página pública **LINA Verify**, chame `POST ${VITE_API_BASE_URL}/api/v1/verify` sem cabeçalho `Authorization`.
3. Para o painel administrativo:
   - Autentique em `POST /api/v1/auth/login` e armazene o `access_token` em memória ou armazenamento seguro da sessão.
   - Envie `Authorization: Bearer <token>` em `/api/v1/records`, `/api/v1/incidents`, `/api/v1/audit-logs` e `/api/v1/auth/*`.
4. Trate erros lendo `response.error.code`, `response.error.message` e `response.error.details`.
5. Se o frontend rodar em outra porta (ex.: `3000`), adicione-a em `CORS_ORIGINS` no `backend/.env`.
