# LINA Security Lab (Ambiente Isolado de Treinamento)

O **LINA Security Lab** é um ambiente de treinamento **100% isolado** da aplicação principal LINA (`backend/`, `frontend/` e `lina_db`), construído para demonstrar de forma controlada e ética:

1. Identificação de vulnerabilidades em uma aplicação fictícia própria (`Atlas Invest Lab v1.0.0-vulnerable`).
2. Demonstração controlada de impacto em ambiente local com dados fictícios.
3. Remediação completa na versão corrigida (`Atlas Invest Lab v1.1.0-secure`).
4. Comprovação automatizada Antes vs. Depois via testes de regressão Pytest.

> **Regras de Segurança do Laboratório**
> - Nunca conectar este laboratório ao banco `lina_db` nem a sistemas de terceiros.
> - Nunca expor a aplicação vulnerável fora de `127.0.0.1`.
> - Utilizar exclusivamente dados fictícios.

---

## Estrutura

```text
security-lab/
├── README.md
├── app/
│   ├── vulnerable_app.py   # Versão v1.0.0-vulnerable (5 falhas deliberadas)
│   └── secure_app.py       # Versão v1.1.0-secure (todas as 5 falhas corrigidas)
├── reports/
│   └── VULNERABILITY_REPORT.md
└── tests/
    └── test_security_lab_regression.py
```

---

## Como executar os testes de regressão (Antes vs. Depois)

Usando o ambiente virtual Python do projeto (na raiz do repositório):

```powershell
.\backend\venv\Scripts\pytest.exe security-lab/tests/test_security_lab_regression.py -v
```

Cada um dos 5 testes executa o mesmo ataque contra `v1.0.0-vulnerable` (provando a vulnerabilidade) e contra `v1.1.0-secure` (provando a correção).

## Como subir a versão vulnerável ou corrigida localmente (opcional, somente `127.0.0.1`)

```powershell
# Versão vulnerável (apenas demonstração controlada local)
$env:PYTHONPATH = "security-lab"
.\backend\venv\Scripts\uvicorn.exe app.vulnerable_app:create_vulnerable_app --factory --host 127.0.0.1 --port 8091

# Versão corrigida
.\backend\venv\Scripts\uvicorn.exe app.secure_app:create_secure_app --factory --host 127.0.0.1 --port 8092
```

Consulte o relatório completo em [reports/VULNERABILITY_REPORT.md](reports/VULNERABILITY_REPORT.md) e a documentação complementar em [../docs/SECURITY_LAB.md](../docs/SECURITY_LAB.md).
