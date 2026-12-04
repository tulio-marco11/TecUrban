# LINA Backend (FastAPI + PostgreSQL)

Backend do MVP **LINA** responsável por infraestrutura, persistência PostgreSQL com SQLAlchemy/Alembic, autenticação Argon2id + JWT, RBAC, **LINA Verify** com assinaturas digitais Ed25519, protocolo de incidentes (0–30 min) e trilha de auditoria.

---

## Pré-requisitos

- **Python 3.13**
- **PostgreSQL 16+** (ou **Docker + Docker Compose**)
- **PowerShell** (Windows) ou shell POSIX

---

## Execução Local (Windows / PowerShell)

### 1. Criar e ativar o ambiente virtual

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Instalar dependências

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Preparar o banco PostgreSQL (usuário sem privilégio de superusuário)

Conectado como administrador do PostgreSQL (`postgres`), crie a role dedicada `lina_app` e o banco `lina_db` usando o modelo em [scripts/init_db.sql](scripts/init_db.sql):

> **Regra de segurança:** a aplicação rejeita explicitamente conexões com o usuário `postgres`. Utilize sempre uma role dedicada de privilégio mínimo (`lina_app`).

Para executar os testes automatizados em banco isolado, crie também `lina_test_db` com dono `lina_app`.

### 4. Configurar variáveis de ambiente

Copie `.env.example` para `.env`:

```powershell
Copy-Item .env.example .env
```

Gere um segredo JWT forte e um par de chaves Ed25519 para assinatura digital:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
python scripts/generate_keys.py
```

Preencha `DATABASE_URL`, `JWT_SECRET_KEY`, `SIGNING_PRIVATE_KEY_PEM` e `SIGNING_PUBLIC_KEY_PEM` no arquivo `backend/.env` (nunca versione `.env` ou chaves privadas).

### 5. Executar migrações Alembic

```powershell
alembic upgrade head
```

### 6. Criar usuário administrador inicial

```powershell
python scripts/seed_admin.py --name "Admin LINA" --email "admin@lina.com.br" --password "SuaSenhaForte123!"
```

### 7. Iniciar o servidor FastAPI

```powershell
uvicorn app.main:app --reload
```

- Saúde da API e banco: `http://127.0.0.1:8000/health`
- Documentação Swagger: `http://127.0.0.1:8000/docs`
- Documentação ReDoc: `http://127.0.0.1:8000/redoc`

---

## Execução com Docker Compose

Na raiz do repositório:

1. Garanta que `backend/.env` exista (preenchido a partir de `backend/.env.example`).
2. Suba o PostgreSQL (com criação automática da role `lina_app`) e o backend:

```powershell
docker compose up --build
```

O contêiner do backend aplica `alembic upgrade head` automaticamente antes de subir o Uvicorn na porta `8000`.

---

## Executar Testes Automatizados (Pytest)

Os testes rodam contra um banco PostgreSQL real (`lina_test_db` por padrão, configurável via `TEST_DATABASE_URL`):

```powershell
cd backend
.\venv\Scripts\pytest.exe -v
```

---

## Estrutura do Backend

```text
backend/
├── alembic/                 # Ambiente e migrações de esquema PostgreSQL
├── alembic.ini
├── app/
│   ├── main.py              # Entrypoint FastAPI, CORS, headers de segurança e rotas
│   ├── core/                # Config (Pydantic Settings), Argon2id/JWT/RBAC, rate limit, erros
│   ├── database/            # Conexão SQLAlchemy + modelos ORM
│   ├── routes/              # health, auth, verification, incidents, audit
│   ├── schemas/             # Contratos Pydantic de entrada e saída
│   └── services/            # Normalização, Ed25519, verificação, auth, incidentes, auditoria
├── scripts/                 # init_db.sql, init_db.sh, generate_keys.py, seed_admin.py
├── tests/                   # Suite Pytest integrada ao PostgreSQL
├── Dockerfile
├── requirements.txt
└── .env.example
```

Consulte o contrato completo de endpoints e integração em [../docs/BACKEND_CONTRACT.md](../docs/BACKEND_CONTRACT.md).
