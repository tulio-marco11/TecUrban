# LINA — Arquitetura do Sistema (`ARCHITECTURE.md`)

Este documento descreve a arquitetura técnica do MVP **LINA**, integrando as entregas dos 4 módulos do projeto: **Backend & Infraestrutura**, **Frontend**, **Segurança & Criptografia** e **Testes, Security Lab & Documentação**.

---

## 1. Visão Geral em Camadas

O frontend nunca acessa o banco de dados diretamente. Toda leitura, escrita, autenticação, autorização e verificação criptográfica passa exclusivamente pela API FastAPI.

```mermaid
flowchart LR
    Investor["Investidor (Browser)"] -->|"HTTPS / HTTP"| FE["Frontend React + TypeScript (Vite :5173)"]
    Admin["Equipe Interna (Admin/Security/Operator)"] -->|"HTTPS / HTTP"| FE

    FE -->|"POST /api/v1/verify (Público)"| API["Backend FastAPI (Uvicorn :8000)"]
    FE -->|"Bearer JWT (/records, /incidents, /audit-logs)"| API

    subgraph Core["Backend LINA (Python 3.13)"]
        API --> RL["Rate Limiter + CORS + Security Headers"]
        RL --> Auth["Argon2id + JWT + RBAC"]
        RL --> Norm["Normalização por Tipo (domain/link/code/wallet)"]
        Norm --> Crypto["SignatureService (Ed25519 lina-record-v1)"]
        Crypto --> KS["VerifierKeyStore (Público)"]
        Crypto --> SP["SigningKeyProvider (Env / KMS)"]
    end

    API -->|"SQLAlchemy 2 + Psycopg 3 (role lina_app)"| PG[("PostgreSQL 16 (lina_db)")]
    Secrets[("Variáveis Protegidas / Secret Manager")] -.->|"Chave Privada Ed25519 + JWT Secret"| SP

    subgraph Lab["Ambiente Isolado"]
        SL["LINA Security Lab (127.0.0.1 / SQLite em memória)"]
    end
```

---

## 2. Componentes Principais

| Camada | Diretório | Tecnologia | Responsabilidade |
| :--- | :--- | :--- | :--- |
| **Frontend Web** | `frontend/` | React 19, TypeScript, Vite, Tailwind CSS | Página inicial, **LINA Verify** público (`/verify`) com detecção automática de tipo e **Painel Administrativo** (`/admin`) autenticado por JWT. |
| **Backend API** | `backend/app/` | Python 3.13, FastAPI, Uvicorn, Pydantic Settings | Exposição de rotas REST versionadas (`/api/v1`), validação de entrada, CORS restrito, rate limiting, tratamento padronizado de erros e OpenAPI/Swagger. |
| **Segurança & Criptografia** | `backend/app/core/keys.py`, `backend/app/services/signature.py`, `backend/app/services/normalization.py` | `cryptography` (Ed25519), `argon2-cffi`, `PyJWT` | Separação estrita entre chave privada (`SigningKeyProvider`) e store de chaves públicas (`VerifierKeyStore`), serialização canônica `lina-record-v1` com prefixo de domínio e normalização segura. |
| **Persistência & Migrações** | `backend/app/database/`, `backend/alembic/` | PostgreSQL 16, SQLAlchemy 2, Psycopg 3, Alembic | Persistência relacional com role de privilégio mínimo (`lina_app`), constraints `CHECK`, índice único parcial para registros ativos e migrações versionadas. |
| **Security Lab (Isolado)** | `security-lab/` | FastAPI + SQLite em memória + Pytest | Aplicação fictícia versionada (`v1.0.0-vulnerable` → `v1.1.0-secure`) para demonstração controlada de 5 vulnerabilidades OWASP e comprovação de correção via regressão. |

---

## 3. Modelo Relacional (`lina_db`)

```mermaid
erDiagram
    users ||--o{ official_records : creates
    users ||--o{ incidents : reports
    users ||--o{ audit_logs : performs
    official_records ||--o{ digital_signatures : signed_by
    official_records ||--o{ incidents : affected_by

    users {
        uuid id PK
        varchar name
        varchar email UK
        varchar password_hash
        varchar role
        boolean is_active
        timestamptz created_at
    }
    official_records {
        uuid id PK
        varchar record_type
        text value
        text normalized_value
        text description
        varchar status
        int version
        text canonical_payload
        timestamptz expires_at
        timestamptz revoked_at
    }
    digital_signatures {
        uuid id PK
        uuid record_id FK
        int record_version
        varchar algorithm
        text signature
        varchar public_key_id
        varchar payload_hash
        timestamptz signed_at
    }
    incidents {
        uuid id PK
        varchar title
        text description
        varchar severity
        varchar status
        varchar response_phase
        uuid affected_record_id FK
        uuid created_by FK
    }
    audit_logs {
        uuid id PK
        uuid user_id FK
        varchar action
        varchar resource
        jsonb details
        varchar ip_address
        timestamptz created_at
    }
```

---

## 4. Fluxo de Verificação Criptográfica (`LINA Verify`)

1. O investidor envia `(record_type, value)` via `POST /api/v1/verify`.
2. O backend aplica `normalize_record_value` rejeitando entradas maliciosas ou malformadas (`422`).
3. O backend consulta `official_records` via ORM parametrizado (priorizando `status = 'active'`).
4. Se não encontrado → retorna `unrecognized` (`not_found`) com aviso explícito de que não implica fraude.
5. Se `revoked` ou `expires_at <= now()` → retorna `unrecognized` (`revoked` ou `expired`).
6. Se ativo e válido:
   - Reconstrói o JSON canônico `lina-record-v1` a partir das colunas vivas do PostgreSQL (incluindo `id`, `record_type`, `normalized_value`, `description`, `status`, `created_at`, `expires_at`, `version` e `public_key_id`).
   - Compara com `canonical_payload` armazenado e valida o SHA-256 (`payload_hash`).
   - Verifica a assinatura **Ed25519** (64 bytes) sobre `b"LINA-OFFICIAL-RECORD-V1\n" + canonical_json` usando exclusivamente `VerifierKeyStore`.
   - Apenas se tudo passar → retorna `status: "official"` (`label: "Oficial"`). Caso contrário, falha de modo fechado (`signature_invalid`).

---

## 5. Fronteiras de Segurança e Evolução Futura

- **Chaves privadas fora do banco e do Git:** carregadas apenas por ambiente protegido ou arquivo externo (pronto para KMS/Vault via `SecretManagerSigningProvider`).
- **Role sem superusuário:** `Settings` rejeita explicitamente conexões PostgreSQL usando o usuário `postgres`.
- **Isolamento do Security Lab:** não compartilha banco, credenciais, processos nem rede externa com a aplicação principal.
- **Próxima fase (pós-MVP):** integração do **LINA Shield** (decodificação EVM com `ethers.js`, classificação de risco `baixo`/`atenção`/`perigo` e simulação de permissões sem movimentar ativos reais).
