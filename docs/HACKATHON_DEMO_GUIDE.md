# LINA — Guia de Demonstração do Hackathon (`HACKATHON_DEMO_GUIDE.md`)

Roteiro prático de **6 minutos** para demonstrar o **LINA** funcionando de ponta a ponta (PostgreSQL + Backend FastAPI + Assinatura Ed25519 + Frontend React + Protocolo de Incidentes + Security Lab).

---

## 1. Preparação Antes de Subir no Palco (2 min antes)

### Passo 1 — Iniciar PostgreSQL local
```powershell
& "$env:LOCALAPPDATA\lina-postgres\pgsql\bin\pg_ctl.exe" -D "$env:LOCALAPPDATA\lina-postgres\data" -l "$env:LOCALAPPDATA\lina-postgres\postgres.log" -o "-h 127.0.0.1 -p 5432" start
```

### Passo 2 — Subir Backend e garantir dados de demonstração (Terminal 1)
```powershell
cd C:\Users\MEmanuel\Desktop\TecUrban\backend
.\venv\Scripts\alembic.exe upgrade head
.\venv\Scripts\python.exe scripts\seed_demo.py
.\venv\Scripts\uvicorn.exe app.main:app --reload
```

### Passo 3 — Subir Frontend (Terminal 2)
```powershell
cd C:\Users\MEmanuel\Desktop\TecUrban\frontend
npm run dev
```

### Checklist de Pré-Voo
- [ ] `http://127.0.0.1:8000/health` retorna `{"status":"ok","database":"connected",...}`
- [ ] `http://127.0.0.1:8000/docs` carrega o Swagger UI
- [ ] `http://localhost:5173` abre a Home do LINA
- [ ] Credencial admin local pronta: `admin@lina.com.br` / `AdminLina2026!Secure`

---

## 2. Roteiro da Apresentação ao Vivo (6 Minutos)

### Ato 1 — O Problema e a Visão Geral (0:00 – 1:00)
- Abra **`http://localhost:5173`**.
- Explique a dor: investidores sofrem phishing com links, domínios, comunicados falsos e carteiras adulteradas.
- Mostre que o **LINA** combina verificação pública com assinatura digital **Ed25519**, painel administrativo com **RBAC**, resposta a incidentes em **0–30 minutos** e laboratório isolado de segurança.

### Ato 2 — LINA Verify Público com Assinatura Ed25519 (1:00 – 2:30)
- Clique em **Verificar agora** (`http://localhost:5173/verify`).
- **Teste 1 (Oficial):** clique em `aurora.finance · domínio · oficial` e clique em **Verificar**.
  - Destaque: o selo **Registro oficial**, o valor normalizado e o cartão de **Assinatura Ed25519 verificada** (`public_key_id` + hash SHA-256 do payload canônico `lina-record-v1`).
- **Teste 2 (Carteira):** clique em `0x71C7…8976F · carteira · oficial` e clique em **Verificar**.
  - Destaque a detecção automática de tipo (`Carteira`) e normalização segura.
- **Teste 3 (Não reconhecido):** clique em `investimento-seguro.example · não reconhecido` e clique em **Verificar**.
  - Destaque a mensagem responsável: **"Não reconhecido" não significa automaticamente fraude**, orientando cautela adicional.

### Ato 3 — Painel Administrativo, Cadastro Assinado e Contenção em Incidentes (2:30 – 4:15)
- Navegue para **Painel** (`http://localhost:5173/admin`).
- Faça login com `admin@lina.com.br` / `AdminLina2026!Secure` (destaque Argon2id + JWT + RBAC no servidor).
- Na aba **Registros oficiais**, cadastre um novo domínio ao vivo (ex.: `oferta2026.lina.com.br` — *"Portal oficial da oferta 2026"*).
  - Volte brevemente em `/verify` e prove que ele já aparece como **Registro oficial** assinado em tempo real!
- Volte em `/admin` → aba **Incidentes (0–30 min)**:
  - Registre um incidente `Crítica`, vincule `oferta2026.lina.com.br` e marque **"Revogar registro imediatamente (10–15 min)"**.
  - Volte em `/verify` e consulte `oferta2026.lina.com.br`: agora aparece imediatamente como **Registro revogado**!
- Mostre a aba **Auditoria** exibindo `LOGIN_SUCCESS`, `RECORD_CREATED`, `INCIDENT_CREATED` e `RECORD_REVOKED` persistidos no PostgreSQL.

### Ato 4 — LINA Security Lab & Testes Automatizados (4:15 – 5:30)
- No terminal (na raiz do projeto), execute a prova ao vivo do **Security Lab** (Antes vs. Depois):
  ```powershell
  .\backend\venv\Scripts\pytest.exe security-lab/tests/test_security_lab_regression.py -v
  ```
- Explique que os 5 testes comprovam de forma ética, local e isolada a exploração na versão `v1.0.0-vulnerable` (SQLi, Broken Access Control, Path Traversal, Senha em texto puro e Exposição de logs) e o bloqueio completo na versão corrigida `v1.1.0-secure`.
- Opcionalmente, mostre a suíte completa de **74 testes automatizados** (`58` backend + `11` frontend + `5` Security Lab) e o Swagger em `http://127.0.0.1:8000/docs`.

### Ato 5 — Encerramento e Próximos Passos (5:30 – 6:00)
- Reforce a arquitetura pronta para escala (Docker Compose, KMS/Vault via `SecretManagerSigningProvider`, Alembic, role PostgreSQL sem superusuário).
- Mencione a próxima fase do roadmap: **LINA Shield** (decodificação e simulação de transações EVM em linguagem simples com `ethers.js`).
