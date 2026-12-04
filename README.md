# LINA — Plataforma de Segurança e Confiança para Investidores

Repositório integrado (**Backend + Frontend**) do MVP **LINA**: verificação pública de links, domínios, códigos de comunicados e carteiras assinados digitalmente (**LINA Verify**), painel administrativo autenticado (Argon2id + JWT + RBAC), protocolo de resposta a incidentes (0–30 min) e trilha de auditoria.

## Estrutura do Projeto

```text
TecUrban/
├── backend/                 # Python 3.13 + FastAPI + PostgreSQL + SQLAlchemy + Alembic + Ed25519
├── frontend/                # React + TypeScript + Vite + Tailwind + Vitest
├── docs/
│   ├── BACKEND_CONTRACT.md  # Contrato oficial da API REST
│   └── FRONTEND_CONTRACT.md # Contrato de integração do frontend
├── docker-compose.yml       # Orquestração PostgreSQL + Backend + Frontend
└── LINA_contexto_e_plano_inicial.md
```

## Como executar tudo junto (Backend + Frontend) no Windows / PowerShell

### 1. Banco de dados PostgreSQL
Garanta que o PostgreSQL esteja rodando em `127.0.0.1:5432` com o banco `lina_db` e o usuário de privilégio mínimo `lina_app` (veja detalhes em [backend/README.md](backend/README.md)).

### 2. Backend (Terminal 1)
```powershell
cd backend
.\venv\Scripts\Activate.ps1
alembic upgrade head
python scripts/seed_demo.py
uvicorn app.main:app --reload
```
- API / Saúde: `http://127.0.0.1:8000/health`
- Swagger UI: `http://127.0.0.1:8000/docs`

### 3. Frontend (Terminal 2)
```powershell
cd frontend
Copy-Item .env.example .env   # se ainda não existir
npm ci
npm run dev
```
- Aplicação Web: `http://localhost:5173`
  - **LINA Verify (Público):** `http://localhost:5173/verify`
  - **Painel Administrativo:** `http://localhost:5173/admin`

### 4. Testes Automatizados
- **Backend (Pytest contra PostgreSQL real `lina_test_db`):**
  ```powershell
  cd backend
  .\venv\Scripts\pytest.exe -v
  ```
- **Frontend (Vitest + TypeScript + Build):**
  ```powershell
  cd frontend
  npm test
  npm run build
  ```

### Alternativa com Docker Compose
Com `backend/.env` preenchido a partir de `backend/.env.example`:
```powershell
docker compose up --build
```
