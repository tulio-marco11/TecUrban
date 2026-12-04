# LINA — Plataforma de Segurança e Confiança para Investidores

Repositório do projeto **LINA**, estruturado para o MVP inicial focado em infraestrutura segura e **LINA Verify** (verificação pública de links, domínios, códigos de comunicados e carteiras assinados digitalmente), além de protocolo de resposta a incidentes (0–30 min) e auditoria.

## Módulos e Documentação

- **Backend e Infraestrutura (`backend/`)**: guia de instalação, banco PostgreSQL, migrações Alembic, Docker e testes em [backend/README.md](backend/README.md).
- **Contrato de Integração da API**: endpoints, RBAC, payloads, códigos de erro e instruções para o time em [docs/BACKEND_CONTRACT.md](docs/BACKEND_CONTRACT.md).
- **Planejamento e Contexto Inicial**: [LINA_contexto_e_plano_inicial.md](LINA_contexto_e_plano_inicial.md).

## Escopo desta Fase (MVP)

- Backend FastAPI + PostgreSQL (role de privilégio mínimo `lina_app`) + SQLAlchemy + Alembic.
- **LINA Verify**: cadastro, normalização por tipo, assinatura digital Ed25519, verificação pública (`Oficial` / `Não reconhecido`) e revogação assinada.
- Autenticação Argon2id + JWT, RBAC no backend, rate limiting, incidentes (0–30 min) e auditoria administrativa.
- *Fora de escopo nesta fase:* LINA Shield e LINA Security Lab.
