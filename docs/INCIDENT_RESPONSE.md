# LINA — Protocolo de Resposta a Incidentes (Primeiros 30 Minutos)

Este documento estabelece o procedimento operacional padrão da equipe do **LINA** para responder de forma rápida, rastreável e verificável a suspeitas de comprometimento de links, domínios, códigos de comunicados, carteiras oficiais ou credenciais administrativas.

---

## 1. Linha do Tempo Operacional (0–30 Minutos + Pós-Incidente)

| Janela | Fase no Backend (`response_phase`) | Objetivo Principal | Ações Obrigatórias |
| :--- | :--- | :--- | :--- |
| **0–5 min** | `0_5_triage` | **Registrar e classificar** | Abrir incidente via `POST /api/v1/incidents` ou Painel Admin (`/admin`), definir gravidade (`low`, `medium`, `high`, `critical`) e vincular `affected_record_id` quando aplicável. |
| **5–10 min** | `5_10_validation` | **Validar e preservar evidências** | Confirmar se há comprometimento real ou falso positivo; exportar trilha `GET /api/v1/audit-logs`, capturar `canonical_payload`, `payload_hash` (SHA-256) e evidências (URL, prints, cabeçalhos, hashes) sem alterar registros originais. |
| **10–15 min** | `10_15_containment` | **Conter o risco** | Revogar imediatamente o registro oficial comprometido (`POST /api/v1/records/{id}/revoke` ou `revoke_affected_record=true`), gerar versão revogada assinada, invalidar sessões/usuários comprometidos (`PATCH /api/v1/auth/users/{id}`) e iniciar rotação de chave Ed25519 caso a chave privada esteja sob suspeita. |
| **15–20 min** | `15_20_communication` | **Comunicar oficialmente** | Cadastrar um código oficial de comunicado de alerta (`record_type: "message_code"`) verificável no **LINA Verify**, publicar nota objetiva nos canais oficiais orientando investidores a não interagirem com o item revogado e atualizar `response_phase` para `15_20_communication`. |
| **20–30 min** | `20_30_monitoring` | **Monitorar e orientar atendimento** | Monitorar consultas no **LINA Verify** (`reason_code: "revoked"`), atualizar o status do incidente, enviar roteiro de respostas ao time de Atendimento e verificar sinais de novas variações de domínio/phishing. |
| **Após 30 min** | `post_incident` | **Investigar e prevenir** | Conduzir análise de causa raiz (RCA), atualizar o incidente para `resolved`/`closed`, produzir relatório pós-incidente, aplicar correções de código/infraestrutura e adicionar testes de regressão automatizados. |

---

## 2. Matriz de Responsabilidades (RACI)

**Legenda:** **R** = Responsável pela execução · **A** = Aprovador/Dono · **C** = Consultado · **I** = Informado

| Etapa | Segurança (`security`) | Desenvolvimento (`operator`/dev) | Comunicação | Administração (`admin`) | Atendimento |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **0–5 min: Triagem e registro** | **A / R** | C | I | I | **R** (recebe relato) |
| **5–10 min: Validação e evidências** | **A / R** | **R** | I | C | C |
| **10–15 min: Contenção / Revogação** | **A / R** | C | I | **R** | I |
| **15–20 min: Comunicação oficial verificável** | C | I | **A / R** | C | I |
| **20–30 min: Monitoramento e atendimento** | **R** | C | C | I | **A / R** |
| **Pós-30 min: RCA, correções e regressão** | **A** | **R** | C | C | I |

### Atribuições por Área
- **Segurança (`role: security`):** lidera triagem, classifica gravidade, executa revogação emergencial de registros oficiais, coordena rotação de chaves Ed25519 e audita `audit_logs`.
- **Desenvolvimento:** analisa logs técnicos, valida integridade da API e do banco, corrige vulnerabilidades na causa raiz e escreve testes de regressão.
- **Comunicação:** redige e publica comunicados oficiais em linguagem clara, vinculando sempre um `message_code` verificável no **LINA Verify**.
- **Administração (`role: admin`):** gerencia revogação/desativação de contas comprometidas (`PATCH /api/v1/auth/users/{id}`), aprova decisões executivas e acompanha obrigações regulatórias.
- **Atendimento:** recebe denúncias de investidores, orienta o uso do **LINA Verify** para confirmar autenticidade e segue o script oficial sem prometer recuperação financeira fora do escopo.

---

## 3. Classificação de Gravidade

| Gravidade | Critério | SLA de Contenção |
| :--- | :--- | :--- |
| `critical` | Comprometimento confirmado de carteira oficial, domínio principal, conta `admin` ou chave privada de assinatura. | **≤ 15 min** (revogação imediata) |
| `high` | Phishing ativo usando link/comunicado oficial desatualizado ou tentativa confirmada de adulteração de registro. | **≤ 15 min** |
| `medium` | Domínio semelhante (typosquatting) externo reportado por investidor, sem comprometimento de ativos internos. | **≤ 30 min** (comunicado preventivo) |
| `low` | Suspeita não confirmada ou dúvida operacional sem evidência de impacto. | **≤ 2 horas** |

---

## 4. Comandos Rápidos de Contenção na API LINA

### Abrir incidente com revogação imediata (10–15 min)
```http
POST /api/v1/incidents
Authorization: Bearer <token_admin_ou_security>
Content-Type: application/json

{
  "title": "Comprometimento de link promocional detectado",
  "description": "Detectado redirecionamento malicioso no link institucional.",
  "severity": "critical",
  "affected_record_id": "<uuid-do-registro-afetado>",
  "revoke_affected_record": true,
  "revocation_reason": "Contenção emergencial 10-15 min"
}
```
> O backend marca o incidente como `contained` na fase `10_15_containment`, revoga o registro oficial atomicamente, assina a versão revogada com Ed25519 e grava eventos em `audit_logs`. Qualquer consulta imediata em `POST /api/v1/verify` passa a retornar `status: "unrecognized"` e `reason_code: "revoked"`.

### Atualizar fase e encerrar incidente
```http
PATCH /api/v1/incidents/<incident_id>
Authorization: Bearer <token>
Content-Type: application/json

{
  "status": "resolved",
  "response_phase": "post_incident"
}
```

---

## 5. Modelo de Comunicado Oficial Verificável (15–20 min)

1. Cadastre o código do comunicado no painel (`/admin` → **Registros oficiais**, tipo `message_code`, ex.: `LINA-ALERTA-2026-01`).
2. Publique o texto padrão:
   > **Comunicado Oficial — Código de Verificação: `LINA-ALERTA-2026-01`**  
   > Informamos que o item `<domínio/link/carteira>` foi **revogado** em `<data/hora UTC>` e não deve mais ser utilizado. Antes de confiar em qualquer comunicação ou link, confirme sua autenticidade em **LINA Verify** utilizando o código acima. A LINA nunca solicita chaves privadas ou frases de recuperação.
