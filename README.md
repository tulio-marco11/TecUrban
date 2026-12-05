# LINA — Plataforma de Segurança e Confiança para Investidores

Solução completa de segurança e confiança para investidores desenvolvida para o Hackathon, unificando os quatro pilares do projeto na branch `main`:

1. **Backend & Infraestrutura (`backend/`)**: FastAPI, PostgreSQL 16 (role sem superusuário `lina_app`), SQLAlchemy 2, Psycopg 3, Alembic, Argon2id, JWT, RBAC, rate limiting e Docker.
2. **Frontend Web (`frontend/`)**: React 19, TypeScript, Vite e Tailwind CSS com **LINA Verify** público (`/verify`) e **Painel Administrativo** autenticado (`/admin`).
3. **Segurança & Criptografia (`backend/app/core/keys.py`, `backend/app/services/signature.py`)**: separação estrita entre chaves privadas (`SigningKeyProvider`) e store público (`VerifierKeyStore`), serialização canônica `lina-record-v1` com prefixo de domínio e assinaturas **Ed25519**.
4. **Testes, Security Lab & Documentação (`security-lab/`, `docs/`)**: 74 testes automatizados (Pytest + Vitest), laboratório isolado de vulnerabilidades Antes vs. Depois, protocolo de resposta a incidentes (0–30 min) e guia completo de demonstração.

---

## Mapa da Documentação

| Documento | Descrição |
| :--- | :--- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Arquitetura do sistema, diagramas, modelo relacional e fluxo criptográfico |
| [docs/BACKEND_CONTRACT.md](docs/BACKEND_CONTRACT.md) | Contrato oficial de endpoints REST, RBAC, payloads e códigos de erro |
| [docs/FRONTEND_CONTRACT.md](docs/FRONTEND_CONTRACT.md) | Contrato de integração HTTP do frontend React |
| [docs/CRYPTO_CONTRACT.md](docs/CRYPTO_CONTRACT.md) | Especificação Ed25519, formato canônico `lina-record-v1` e normalização |
| [docs/TEST_PLAN.md](docs/TEST_PLAN.md) | Plano de testes, matriz de cobertura e relatório real de execução (74 testes) |
| [docs/SECURITY_LAB.md](docs/SECURITY_LAB.md) | Documentação do ambiente isolado LINA Security Lab (`v1.0.0` → `v1.1.0`) |
| [security-lab/reports/VULNERABILITY_REPORT.md](security-lab/reports/VULNERABILITY_REPORT.md) | Relatório técnico das 5 vulnerabilidades fictícias e suas correções |
| [docs/INCIDENT_RESPONSE.md](docs/INCIDENT_RESPONSE.md) | Protocolo operacional de resposta a incidentes (0–30 min + RACI) |
| [docs/HACKATHON_DEMO_GUIDE.md](docs/HACKATHON_DEMO_GUIDE.md) | Roteiro cronometrado de 6 minutos para a demonstração do Hackathon |
| [backend/README.md](backend/README.md) | Guia detalhado de configuração do backend e PostgreSQL |

---

## Estrutura do Repositório

```text
TecUrban/
├── backend/                     # API FastAPI + PostgreSQL + Alembic + Ed25519 + Pytest (58 testes)
├── frontend/                    # React + TypeScript + Vite + Vitest (11 testes)
├── security-lab/                # Laboratório isolado: Atlas Invest Lab v1.0.0 -> v1.1.0 (5 testes)
├── docs/                        # Arquitetura, contratos, plano de testes, incidentes e guia de demo
├── docker-compose.yml           # Orquestração PostgreSQL + Backend + Frontend
└── LINA_contexto_e_plano_inicial.md
```

---

## Guia de Instalação e Execução Local (Windows / PowerShell)

### Pré-requisitos
- **Python 3.13**
- **Node.js 22+ / npm**
- **PostgreSQL 16+** (ou **Docker Desktop**)

### 1. Configurar e iniciar o PostgreSQL
Crie a role de privilégio mínimo `lina_app` (a aplicação **proíbe** o uso do superusuário `postgres`) e os bancos `lina_db` e `lina_test_db` seguindo [backend/scripts/init_db.sql](backend/scripts/init_db.sql).

### 2. Instalar e iniciar o Backend (Terminal 1)
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # preencha DATABASE_URL, JWT_SECRET_KEY e chaves Ed25519
python scripts/generate_keys.py  # gera chaves Ed25519 para desenvolvimento
alembic upgrade head
python scripts/seed_demo.py      # cria admin local e 4 registros oficiais assinados
uvicorn app.main:app --reload
```
- Saúde da API e banco: `http://127.0.0.1:8000/health`
- Documentação Swagger: `http://127.0.0.1:8000/docs`

### 3. Instalar e iniciar o Frontend (Terminal 2)
```powershell
cd frontend
Copy-Item .env.example .env
npm ci
npm run dev
```
- Aplicação Web: `http://localhost:5173`
  - **LINA Verify (Público):** `http://localhost:5173/verify`
  - **Painel Administrativo:** `http://localhost:5173/admin`

### 4. Alternativa com Docker Compose
Com `backend/.env` configurado a partir de `backend/.env.example`:
```powershell
docker compose up --build
```

---

## Executar Toda a Suíte de Testes (74 Testes)

```powershell
# 1. Backend (58 testes integrados ao PostgreSQL lina_test_db)
cd backend
.\venv\Scripts\pytest.exe -v

# 2. LINA Security Lab (5 testes de regressão Antes vs. Depois)
cd ..
.\backend\venv\Scripts\pytest.exe security-lab/tests/test_security_lab_regression.py -v

# 3. Frontend (11 testes Vitest + oxlint + build TypeScript/Vite)
cd frontend
npm run lint
npm test
npm run build
```
