# LINA — Plano de Testes e Relatório de Execução (`TEST_PLAN.md`)

Este documento consolida a estratégia de testes automatizados do projeto **LINA**, sua matriz de rastreabilidade por requisito e o relatório real da última execução validada na branch `main`.

---

## 1. Estratégia e Ferramentas

| Escopo | Ferramenta | Ambiente de Execução | Total de Testes |
| :--- | :--- | :--- | :---: |
| **Backend (Unitário + Integração + E2E)** | Pytest + FastAPI `TestClient` + SQLAlchemy/Alembic | PostgreSQL 16 real (`lina_test_db`, role `lina_app`) | **58** |
| **Frontend (UI + Serviços HTTP + RBAC)** | Vitest + Testing Library (`jsdom`) + `oxlint` + `tsc` | Node.js 24 / Vite 8 | **11** |
| **LINA Security Lab (Regressão Antes vs. Depois)** | Pytest + FastAPI `TestClient` | SQLite em memória + sandbox temporária | **5** |
| **Total Geral Automatizado** | | | **74 testes** |

---

## 2. Matriz de Cobertura

| Dimensão Obrigatória | Arquivos de Teste | Cenários Cobertos |
| :--- | :--- | :--- |
| **Endpoints da API & Saúde** | `backend/tests/test_health.py` | `GET /health` conectado (`200`) e degradado (`503` sem vazar senha/SQL), `/docs`, `/openapi.json`, `GET /api/v1/public-key`. |
| **Validação e Normalização de Entradas** | `backend/tests/test_normalization.py`, `backend/tests/test_verification.py` | Domínios (subdomínios preservados, IDNA/punycode, rejeição de `..`, `\`, esquema/porta), links (`http`/`https`, remoção de `:80`/`:443`, rejeição de `javascript:`, `data:`, `user:pass@`, `\`), códigos de comunicado, carteiras (EVM, Bech32 case-insensitive, Base58 case-sensitive). |
| **Autenticação (Argon2id + JWT)** | `backend/tests/test_auth.py` | Hash `$argon2id$` (nunca texto puro), login válido/inválido + auditoria `LOGIN_FAILED`, `GET /api/v1/auth/me`, rejeição de token ausente/adulterado, rejeição de senha fraca e conta inativa. |
| **Autorização (RBAC no Backend)** | `backend/tests/test_auth.py`, `backend/tests/test_verification.py`, `backend/tests/test_incidents.py` | Perfis `admin`, `security`, `operator` e `viewer`: restrição de gestão de usuários a `admin`, revogação de registros e auditoria a `admin`/`security`, contenção em incidentes bloqueada para `operator`/`viewer`, proteção contra auto-desativação de `admin`. |
| **Assinaturas Digitais (Ed25519)** | `backend/tests/test_signature.py`, `backend/tests/test_integration_e2e.py` | Serialização determinística entre fusos horários, assinatura/verificação `Ed25519` com prefixo `LINA-OFFICIAL-RECORD-V1\n`, rejeição de adulteração de assinatura ou `description` no banco, chave desconhecida (fail-closed) e rotação de chaves (`TRUSTED_PUBLIC_KEYS_JSON`). |
| **Verificação de Registros (`LINA Verify`)** | `backend/tests/test_verification.py`, `frontend/src/pages/VerifyPage.test.tsx`, `frontend/src/services/verificationService.test.ts` | Cadastro e consulta dos 4 tipos, duplicidade ativa (`409`), revogação versionada + reemissão após revogação, expiração (`expired`), aviso explícito de que "Não reconhecido" não implica fraude, contrato HTTP real no frontend. |
| **Tratamento Padronizado de Erros & Hardening** | `backend/tests/test_security.py`, `backend/tests/test_integration_e2e.py` | Bloqueio do superusuário `postgres` em `Settings`, tamanho mínimo de `JWT_SECRET_KEY`, rate limit (`429` + `Retry-After`), CORS restrito, cabeçalhos de segurança (`nosniff`, `DENY`, `no-referrer`), envelope `{ error: { code, message, details } }` para 401/403/404/409/422. |
| **Integração com Banco de Dados** | `backend/tests/conftest.py`, `backend/tests/test_integration_e2e.py` | Migração Alembic `upgrade head` no banco real `lina_test_db`, fluxo E2E completo (usuários → registros → adulteração direta no PostgreSQL → incidente + contenção → auditoria). |
| **Frontend Administrativo** | `frontend/src/pages/AdminPage.test.tsx` | Login real e erro em credenciais inválidas, carregamento de registros/incidentes/auditoria, bloqueio visual de auditoria para perfil `operator`. |
| **Security Lab (Regressão)** | `security-lab/tests/test_security_lab_regression.py` | 5 testes Antes (`v1.0.0-vulnerable`) vs. Depois (`v1.1.0-secure`): SQLi, Broken Access Control, Path Traversal/Upload, Senha em texto puro/vazamento de SQL e Auditoria/exposição de logs. |

---

## 3. Como Executar Todas as Suítes

### Backend (com PostgreSQL rodando)
```powershell
cd backend
.\venv\Scripts\pytest.exe -v
```

### LINA Security Lab (regressão Antes vs. Depois)
```powershell
.\backend\venv\Scripts\pytest.exe security-lab/tests/test_security_lab_regression.py -v
```

### Frontend (Lint + Vitest + TypeScript/Build)
```powershell
cd frontend
npm run lint
npm test
npm run build
```

---

## 4. Relatório da Última Execução Validada

- **Data:** `2026-12-04`
- **Branch:** `main`
- **Ambiente:** Windows (PowerShell), Python `3.13.2`, PostgreSQL `16.8` (`lina_test_db`, role `lina_app`), Node.js `v24.14.0`

| Suíte | Resultado | Tempo | Observação |
| :--- | :---: | :---: | :--- |
| `backend/tests/` (Pytest) | **58 passed / 0 failed** | `3.85s` | Conectado ao PostgreSQL real com migração Alembic |
| `security-lab/tests/` (Pytest) | **5 passed / 0 failed** | `1.46s` | 5/5 vulnerabilidades reproduzidas antes e bloqueadas depois |
| `frontend` (`vitest run`) | **11 passed / 0 failed** | `2.46s` | 3 arquivos de teste (`VerifyPage`, `AdminPage`, `verificationService`) |
| `frontend` (`oxlint`) | **0 errors / 0 warnings** | `0.05s` | 24 arquivos analisados |
| `frontend` (`tsc -b && vite build`) | **Sucesso** | `0.23s` | Bundle de produção gerado sem erros |
