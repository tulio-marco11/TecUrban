# LINA — Frontend

Aplicação de demonstração do LINA Verify, uma interface para consultar identificadores
de ativos, domínios e carteiras na base oficial.

## Requisitos

- Node.js 20.19+ ou 22.12+
- npm

## Instalação e execução

No PowerShell:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

O Vite informa o endereço local no terminal. A navegação disponibiliza:

- `/` — apresentação da plataforma
- `/verify` — consulta de domínio, link, ativo ou carteira
- `/admin` — visualização antecipada com dados simulados

## Variáveis de ambiente

Configure-as em `frontend/.env` antes de iniciar o Vite:

| Variável | Padrão demonstrativo | Descrição |
| --- | --- | --- |
| `VITE_API_URL` | `http://localhost:8000` | URL base do backend FastAPI |
| `VITE_USE_MOCK` | `true` no `.env.example` | Com `true`, usa respostas simuladas com atraso de aproximadamente 600 ms; use `false` para chamar a API real |

O exemplo `aurora.finance` retorna um registro oficial simulado; o outro exemplo
demonstra um resultado não reconhecido. A ausência na base não significa necessariamente
fraude. O painel administrativo também é explicitamente identificado como demonstrativo.

O endpoint e os contratos esperados estão documentados em
[docs/FRONTEND_CONTRACT.md](./docs/FRONTEND_CONTRACT.md).

## Validação

```powershell
npm run test
npm run build
```
