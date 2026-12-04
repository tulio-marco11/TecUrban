# Contrato do Frontend LINA (Integrado ao Backend)

Este documento descreve a integração HTTP real entre o frontend React/TypeScript (`frontend/`) e o backend FastAPI (`backend/`), em total alinhamento com [BACKEND_CONTRACT.md](BACKEND_CONTRACT.md).

## Configuração

Arquivo `frontend/.env` (gerado a partir de `frontend/.env.example`):

```env
VITE_API_URL=http://127.0.0.1:8000
VITE_USE_MOCK=false
```

- Com `VITE_USE_MOCK=false` (padrão), todas as consultas do **LINA Verify** e operações do **Painel Administrativo** chamam diretamente a API FastAPI.
- O modo de demonstração offline (`VITE_USE_MOCK=true`) permanece disponível para apresentações sem backend.

## Endpoints consumidos pelo Frontend

### 1. LINA Verify (Público)

- `POST /api/v1/verify`
  - **Body:** `{ "record_type": "link" | "domain" | "message_code" | "wallet", "value": "..." }`
  - **Resposta (`200 OK`):** `VerifyResponse` com `status` (`"official"` ou `"unrecognized"`), `label`, `reason_code` (`verified_official`, `not_found`, `revoked`, `expired`, `signature_invalid`), `message`, `disclaimer`, `normalized_value`, `checked_at`, `record` e `signature` (incluindo verificação Ed25519 e `payload_hash`).
- `GET /api/v1/public-key`
  - Retorna a chave pública Ed25519 confiável em formato PEM.

### 2. Painel Administrativo (JWT + RBAC)

- `POST /api/v1/auth/login` — autenticação por e-mail/senha; armazena o token JWT em `sessionStorage`.
- `GET /api/v1/auth/me` — valida a sessão atual e retorna perfil/role do usuário.
- `GET /api/v1/records` — lista registros oficiais cadastrados.
- `POST /api/v1/records` — cadastra e assina digitalmente um novo registro oficial (`admin`, `security`, `operator`).
- `POST /api/v1/records/{record_id}/revoke` — revoga um registro ativo e assina a nova versão (`admin`, `security`).
- `GET /api/v1/incidents` — lista incidentes do protocolo 0–30 min.
- `POST /api/v1/incidents` — registra incidente com opção de revogação imediata do registro afetado.
- `PATCH /api/v1/incidents/{incident_id}` — atualiza status/fase do incidente.
- `GET /api/v1/audit-logs` — exibe trilha de auditoria administrativa (`admin`, `security`).

## Tratamento de erros

O cliente HTTP (`frontend/src/services/apiClient.ts`) lê o envelope padronizado do backend:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Mensagem segura em português.",
    "details": []
  }
}
```

Em caso de `401 Unauthorized` no painel administrativo, a sessão é encerrada automaticamente e o formulário de login é exibido.
