# Contrato do frontend LINA

Este contrato descreve a integração HTTP que o frontend espera do backend FastAPI.
As telas administrativas desta entrega usam dados simulados e não chamam endpoints de
administração. O frontend usa dados locais apenas quando `VITE_USE_MOCK=true`.

## Configuração

```env
VITE_API_URL=http://localhost:8000
VITE_USE_MOCK=false
```

O prefixo e a URL base são concatenados sem barra duplicada. Com mocks habilitados,
nenhuma requisição HTTP é feita; a resposta de demonstração leva aproximadamente 600 ms.

## Verificação

### `POST /api/v1/verify`

**Request** — `Content-Type: application/json`

```json
{
  "query": "aurora.finance",
  "query_type": "domain"
}
```

`query` é a entrada normalizada sem espaços externos. `query_type` aceita exatamente:
`url`, `domain`, `asset_code` ou `wallet_address`.

**Resposta oficial** — HTTP `200`

```json
{
  "status": "official",
  "query": "aurora.finance",
  "query_type": "domain",
  "record": {
    "name": "Aurora Digital Assets",
    "category": "Plataforma de ativos digitais",
    "official_domain": "aurora.finance",
    "asset_code": "AURA",
    "network": "Ethereum",
    "wallet_address": "0x71C7656EC7ab88b098defB751B7401B5f6d8976F",
    "verified_at": "2026-11-18T14:30:00Z"
  },
  "message": "Este registro consta na base oficial do LINA."
}
```

**Resposta sem correspondência** — HTTP `200`

```json
{
  "status": "not_recognized",
  "query": "investimento-seguro.example",
  "query_type": "domain",
  "message": "Este identificador não foi encontrado na base oficial do LINA."
}
```

As respostas compartilham estes contratos TypeScript:

```ts
type QueryType = 'url' | 'domain' | 'asset_code' | 'wallet_address'

interface VerificationRequest {
  query: string
  query_type: QueryType
}

interface OfficialRecord {
  name: string
  category: string
  official_domain: string
  asset_code: string
  network: string
  wallet_address: string
  verified_at: string
}

type VerificationResult =
  | {
      status: 'official'
      query: string
      query_type: QueryType
      record: OfficialRecord
      message: string
    }
  | {
      status: 'not_recognized'
      query: string
      query_type: QueryType
      message: string
    }
```

`verified_at` deve ser uma data/hora ISO 8601. O cliente valida os campos estruturais
antes de renderizar a resposta. Para respostas HTTP não-2xx, o cliente procura `detail`
ou `message` em JSON; se ambos não existirem, mostra um erro com o status HTTP.

### Estados de falha esperados

O backend deve retornar status HTTP apropriado e, quando possível, um corpo JSON como:

```json
{
  "detail": "Serviço temporariamente indisponível."
}
```

Timeouts, indisponibilidade de rede, respostas não-2xx e JSON fora do contrato são
apresentados como erro de consulta, com opção de tentar novamente. Uma resposta
`not_recognized` não é um erro HTTP e não deve ser interpretada como confirmação de fraude.
