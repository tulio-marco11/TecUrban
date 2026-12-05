# LINA Security Lab — Documentação Técnica (`SECURITY_LAB.md`)

O **LINA Security Lab** atende à frente de demonstração prática de segurança ofensiva ética e defensiva do projeto LINA: identificar falhas reais em uma aplicação fictícia controlada, demonstrar impactos em ambiente isolado, aplicar correções definitivas e comprovar tudo com testes de regressão automatizados.

---

## 1. Garantias de Isolamento e Ética

1. **Zero conexão com sistemas externos:** nenhuma requisição sai da máquina local.
2. **Zero compartilhamento com a aplicação principal:** o laboratório não acessa o banco `lina_db`, não lê `backend/.env` e não usa as chaves Ed25519 do LINA Verify.
3. **Banco e arquivos efêmeros:** utiliza SQLite em memória e diretórios temporários isolados (`tempfile.mkdtemp` / `tmp_path` do Pytest).
4. **Dados 100% fictícios:** contas (`admin@atlas-lab.local`, `investidor@atlas-lab.local`), carteiras (`0x1111...`) e documentos simulados.
5. **Bind estritamente local:** instruções limitadas a `127.0.0.1`.

---

## 2. Aplicação Fictícia Versionada (`Atlas Invest Lab`)

Baseada nos módulos previstos no planejamento (`login`, `painel admin`, `envio de documentos`, `API/banco`, `atualização simulada em blockchain de teste` e `logs`):

- **Versão Vulnerável (`v1.0.0-vulnerable`):** [security-lab/app/vulnerable_app.py](../security-lab/app/vulnerable_app.py)
- **Versão Corrigida (`v1.1.0-secure`):** [security-lab/app/secure_app.py](../security-lab/app/secure_app.py)

---

## 3. Catálogo de Vulnerabilidades e Remediação

| Código | Falha (`v1.0.0-vulnerable`) | Impacto Demonstrado (Local) | Correção (`v1.1.0-secure`) |
| :--- | :--- | :--- | :--- |
| **LAB-VULN-01** | SQL Injection no `POST /lab/login` | Login como `admin` sem senha usando `' --` | Consulta parametrizada (`?`) + validação de hash |
| **LAB-VULN-02** | Autorização baseada em header do cliente (`X-User-Role`) em `/lab/admin/blockchain/update` | Atacante sem login altera registro de carteira na blockchain de teste | JWT assinado + verificação de `role == "admin"` no servidor + validação de endereço EVM |
| **LAB-VULN-03** | Path Traversal e extensão irrestrita em `/lab/documents/upload` | Gravação de `../escaped_poc.html` fora da pasta de uploads | Autenticação JWT, bloqueio de `/`, `\`, `..`, allowlist (`.pdf`, `.txt`), UUID e `Path.resolve()` |
| **LAB-VULN-04** | Senha em texto puro no banco + vazamento da query SQL no erro 500 | Exposição de senha em claro e da estrutura SQL da tabela | Hash **Argon2id** (`$argon2id$`) e handler global sanitizado |
| **LAB-VULN-05** | Logs de debug públicos com segredo interno e ausência de trilha de auditoria | Qualquer cliente lê `INTERNAL_DEBUG_SECRET` e mutações ficam sem rastro | Tabela `lab_audit_logs` obrigatória + endpoint restrito a JWT `admin` |

---

## 4. Como Reproduzir e Comprovar as Correções

Execute a suíte de regressão automatizada na raiz do repositório:

```powershell
.\backend\venv\Scripts\pytest.exe security-lab/tests/test_security_lab_regression.py -v
```

Saída esperada: **5 passed** (cada teste valida explicitamente o comportamento vulnerável em `v1.0.0-vulnerable` e a mitigação efetiva em `v1.1.0-secure`).

Para o relatório detalhado de evidências, consulte [security-lab/reports/VULNERABILITY_REPORT.md](../security-lab/reports/VULNERABILITY_REPORT.md).
