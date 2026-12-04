# LINA --- Contexto e plano inicial de desenvolvimento

## 1. Objetivo do projeto

O LINA é uma solução de segurança e confiança para investidores,
proposta para um Hackathon. O objetivo é permitir que um investidor
verifique rapidamente se uma comunicação, link ou carteira é
oficialmente reconhecida por uma empresa e compreenda, em linguagem
simples, o que uma transação de carteira pretende autorizar.

O projeto também inclui um laboratório isolado para testar uma aplicação
fictícia, identificar vulnerabilidades, demonstrar seus impactos de
forma controlada, corrigi-las e comprovar as correções com testes
automatizados.

**Regra de segurança:** testes de vulnerabilidade e testes de carga
devem ocorrer exclusivamente em aplicações próprias, ambientes locais ou
ambientes explicitamente autorizados, com dados fictícios. Nunca testar
sistemas de terceiros.

## 2. Componentes do produto

### 2.1. LINA Verify

Serviço público para verificar: - Links e domínios. - Códigos de
comunicados ou mensagens. - Endereços de carteiras.

O resultado deve ser apresentado em linguagem clara: - **Oficial:**
registro válido, ativo e com assinatura digital verificada. - **Não
reconhecido:** não foi possível confirmar a autenticidade.

"Não reconhecido" não deve ser tratado automaticamente como "fraude",
pois pode haver registros legítimos ainda não cadastrados.

O serviço consulta um registro oficial assinado digitalmente. A
assinatura deve cobrir os dados relevantes do registro, incluindo
identificador, tipo, valor, validade e status ou versão. A chave privada
deve ficar protegida fora do banco de dados e do código-fonte. A chave
pública pode ser usada para verificar assinaturas.

### 2.2. LINA Shield

Módulo avançado para analisar transações fictícias ou simuladas: -
Identificar a função chamada. - Decodificar parâmetros. - Identificar o
contrato e o destinatário. - Mostrar o valor envolvido. - Identificar
permissões concedidas. - Sinalizar contratos desconhecidos e permissões
excessivas. - Explicar em português o possível efeito da operação. -
Classificar o risco como **baixo**, **atenção** ou **perigo**.

A análise deve deixar claras suas limitações. A ausência de alertas não
garante que uma transação seja segura.

No nível avançado, simular saldos e permissões antes e depois da
transação, sem movimentar ativos reais.

### 2.3. LINA Security Lab

Laboratório isolado que pode: - Usar uma aplicação fictícia desenvolvida
pelo time; ou - Usar uma aplicação de treinamento como OWASP Juice Shop.

A aplicação fictícia pode conter: - Login e autenticação. - Painel
administrativo. - Envio de documentos. - API/backend. - Banco de
dados. - Rotina simulada de atualização de registros em uma blockchain
de teste. - Logs e monitoramento.

O time deve documentar a aplicação e sua versão, encontrar
vulnerabilidades, demonstrar o impacto somente no laboratório, corrigir
as falhas e criar testes automatizados para comprovar as correções.

### 2.4. Protocolo de resposta a incidentes

Definir como a empresa responde nos primeiros 30 minutos: - 0--5 min:
registrar e classificar a suspeita. - 5--10 min: validar a ameaça e
preservar evidências. - 10--15 min: conter o risco, por exemplo,
revogando registros comprometidos. - 15--20 min: publicar comunicação
oficial por canal verificável. - 20--30 min: monitorar, atualizar o
alerta e orientar atendimento. - Depois: investigação, relatório e ações
preventivas.

Responsabilidades possíveis: segurança, desenvolvimento, comunicação,
administração e atendimento.

------------------------------------------------------------------------

## 3. Tecnologias escolhidas

As tecnologias definidas para o projeto são:

  Camada                  Tecnologia
  ----------------------- --------------------------------------------------
  Backend                 Python + FastAPI
  Banco de dados          PostgreSQL
  Frontend                React + TypeScript
  ORM                     SQLAlchemy
  Driver PostgreSQL       Psycopg
  Migrações do banco      Alembic
  Configurações           Pydantic Settings
  Servidor ASGI           Uvicorn
  Web3                    ethers.js, quando o LINA Shield for desenvolvido
  Testes backend          Pytest
  Testes frontend         Vitest
  Ambiente reproduzível   Docker, recomendado
  Controle de versão      Git

### Por que essa stack?

-   FastAPI permite criar APIs Python de forma rápida e organizada.
-   PostgreSQL oferece um banco relacional robusto.
-   SQLAlchemy faz o mapeamento entre objetos Python e tabelas.
-   Alembic controla a evolução do esquema do banco.
-   React + TypeScript permite construir interfaces reutilizáveis e
    tipadas.
-   ethers.js facilita decodificar dados de transações EVM.

Não é necessário implementar todos os componentes de uma vez. O
desenvolvimento deve começar pelo LINA Verify.

------------------------------------------------------------------------

## 4. Arquitetura inicial

O frontend não deve acessar o PostgreSQL diretamente.

Fluxo geral:

1.  O usuário interage com o frontend React.
2.  O frontend chama a API FastAPI por HTTP/JSON.
3.  O backend valida a entrada e as permissões.
4.  O backend executa as regras de negócio.
5.  O backend consulta ou atualiza o PostgreSQL por meio do SQLAlchemy.
6.  Para registros oficiais, o backend também valida ou produz
    assinaturas digitais.
7.  O backend retorna o resultado ao frontend.

Visão simplificada:

``` text
LINA
├── Frontend (React + TypeScript)
│   ├── LINA Verify
│   ├── LINA Shield
│   └── Painel administrativo
│
└── Backend (Python + FastAPI)
    ├── Autenticação e autorização
    ├── API de verificação
    ├── Serviço de assinaturas
    ├── Serviço de incidentes
    ├── SQLAlchemy
    └── PostgreSQL
```

------------------------------------------------------------------------

## 5. Estrutura de diretórios planejada

Estrutura inicial sugerida:

``` text
LINA/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   └── config.py
│   │   ├── database/
│   │   │   ├── connection.py
│   │   │   └── models.py
│   │   ├── routes/
│   │   │   ├── auth.py
│   │   │   ├── verification.py
│   │   │   └── incidents.py
│   │   ├── services/
│   │   │   ├── signature.py
│   │   │   └── verification.py
│   │   └── schemas/
│   │       ├── user.py
│   │       └── records.py
│   ├── tests/
│   ├── requirements.txt
│   ├── .env
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── App.tsx
│   └── package.json
│
├── docker-compose.yml
├── .gitignore
└── README.md
```

A estrutura pode ser ajustada conforme a implementação evoluir, mas deve
manter separação entre rotas, regras de negócio, modelos, esquemas e
configuração.

------------------------------------------------------------------------

## 6. Modelo inicial do banco de dados

O banco inicial terá o nome:

``` text
lina_db
```

Tabelas iniciais planejadas:

### 6.1. `users`

Armazena administradores e usuários autorizados.

  Campo           Tipo sugerido   Observação
  --------------- --------------- -------------------------------------
  id              UUID            Chave primária
  name            VARCHAR         Nome
  email           VARCHAR         Único
  password_hash   VARCHAR         Nunca armazenar senha em texto puro
  role            VARCHAR         Papel/permissão
  created_at      TIMESTAMP       Data de criação

### 6.2. `official_records`

Armazena links, domínios, códigos e carteiras reconhecidos.

  Campo         Tipo sugerido         Observação
  ------------- --------------------- --------------------------------------
  id            UUID                  Chave primária
  record_type   VARCHAR               link, domain, message_code ou wallet
  value         TEXT                  Valor cadastrado
  description   TEXT                  Descrição
  status        VARCHAR               active ou revoked
  created_at    TIMESTAMP             Criação
  expires_at    TIMESTAMP, nullable   Validade opcional

Considerar também uma versão do registro e uma representação canônica
dos dados assinados. Definir normalização por tipo: por exemplo, não
comparar endereços de carteira de maneira descuidada nem confiar em URLs
sem validação.

### 6.3. `digital_signatures`

Armazena metadados e assinaturas dos registros oficiais.

  Campo           Tipo sugerido   Observação
  --------------- --------------- --------------------------------
  id              UUID            Chave primária
  record_id       UUID            Chave estrangeira
  signature       TEXT            Assinatura digital
  public_key_id   VARCHAR         Identificador da chave pública
  signed_at       TIMESTAMP       Data da assinatura

A assinatura deve ser validada contra uma chave pública confiável. A
chave privada nunca deve ser armazenada nessa tabela ou versionada no
Git. Deve ficar em um gerenciador de segredos ou configuração protegida
do ambiente.

### 6.4. `incidents`

Registra incidentes.

  Campo         Tipo sugerido   Observação
  ------------- --------------- ---------------------
  id            UUID            Chave primária
  title         VARCHAR         Título
  description   TEXT            Descrição
  severity      VARCHAR         Gravidade
  status        VARCHAR         Estado do incidente
  created_at    TIMESTAMP       Criação

### 6.5. `audit_logs`

Registra ações administrativas relevantes.

  Campo        Tipo sugerido   Observação
  ------------ --------------- ---------------------------------------
  id           UUID            Chave primária
  user_id      UUID            Usuário responsável, quando aplicável
  action       VARCHAR         Ação executada
  resource     VARCHAR         Recurso afetado
  created_at   TIMESTAMP       Data e hora

Relacionamentos iniciais: - `users` 1:N `audit_logs`. -
`official_records` 1:N `digital_signatures`. - `users` 1:N `incidents`,
caso seja adicionado `created_by`.

Esse é um esquema inicial, não necessariamente definitivo. Antes de
implementar, revisar constraints, índices, exclusões, auditoria,
versionamento e regras de integridade.

------------------------------------------------------------------------

## 7. Configuração inicial do ambiente Windows

O desenvolvimento será feito no Windows, usando Visual Studio Code e
PowerShell.

### 7.1. Ferramentas necessárias

Instalar: - Visual Studio Code: https://code.visualstudio.com/ - Python
3.13: https://www.python.org/downloads/ - PostgreSQL para Windows:
https://www.postgresql.org/download/windows/ - Node.js LTS:
https://nodejs.org/

Durante a instalação do PostgreSQL, manter o pgAdmin 4 selecionado.

### 7.2. Verificar instalações

Abrir o terminal integrado do VS Code e executar:

``` powershell
python --version
node --version
npm --version
psql --version
```

Se `psql` não for reconhecido, verificar se a pasta `bin` do PostgreSQL
está no PATH do Windows.

### 7.3. Criar as pastas

``` powershell
mkdir C:\Projetos
cd C:\Projetos
mkdir LINA
cd LINA

mkdir backend
mkdir frontend
```

### 7.4. Criar ambiente virtual Python

``` powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Se o PowerShell bloquear a ativação, investigar a política de execução
antes de alterar configurações. Uma alternativa é ativar pelo Prompt de
Comando:

``` cmd
venv\Scripts\activate.bat
```

### 7.5. Instalar dependências iniciais

Com o ambiente virtual ativo:

``` powershell
python -m pip install --upgrade pip
pip install fastapi uvicorn sqlalchemy "psycopg[binary]" pydantic-settings alembic
```

Salvar dependências:

``` powershell
pip freeze > requirements.txt
```

### 7.6. Criar o banco PostgreSQL

No pgAdmin 4: 1. Conectar ao servidor PostgreSQL local. 2. Abrir
Databases. 3. Selecionar Create → Database. 4. Nomear o banco como
`lina_db`. 5. Salvar.

Não utilizar o superusuário PostgreSQL pela aplicação. Criar um usuário
próprio, com permissões limitadas ao banco LINA.

------------------------------------------------------------------------

## 8. Ordem de desenvolvimento

Seguir esta sequência, validando cada etapa antes de avançar.

### Etapa 1 --- Ambiente

-   Instalar VS Code, Python, PostgreSQL e Node.js.
-   Confirmar versões no terminal.
-   Criar diretórios do projeto.
-   Criar e ativar `venv`.
-   Instalar dependências.

**Critério de conclusão:** todos os comandos de versão funcionam e o
ambiente virtual está ativo.

### Etapa 2 --- Banco de dados

-   Criar `lina_db`.
-   Criar usuário PostgreSQL específico para a aplicação.
-   Configurar variáveis de ambiente.
-   Criar conexão SQLAlchemy.
-   Testar conexão com o banco.

**Critério de conclusão:** backend Python conecta ao PostgreSQL com
credenciais próprias da aplicação.

### Etapa 3 --- Estrutura FastAPI

-   Criar `main.py`.
-   Criar endpoint de saúde `/health`.
-   Configurar documentação automática do FastAPI.
-   Testar servidor local.

Comando previsto para executar:

``` powershell
uvicorn app.main:app --reload
```

A documentação interativa do FastAPI ficará disponível em:

``` text
http://127.0.0.1:8000/docs
```

### Etapa 4 --- Modelos e migrações

-   Criar modelos SQLAlchemy.
-   Configurar Alembic.
-   Gerar primeira migração.
-   Aplicar migração.
-   Conferir tabelas no PostgreSQL.

**Critério de conclusão:** tabelas iniciais criadas por migração, sem
depender de criação manual no pgAdmin.

### Etapa 5 --- Primeira funcionalidade

-   Criar cadastro de registro oficial.
-   Criar consulta de registro.
-   Criar validações de entrada.
-   Criar testes automatizados.
-   Implementar assinatura e verificação digital.

**Critério de conclusão:** API consegue cadastrar e consultar registros
e verificar sua assinatura.

### Etapa 6 --- Frontend

-   Criar aplicação React + TypeScript.
-   Criar página pública LINA Verify.
-   Criar formulário de consulta.
-   Conectar frontend à API.
-   Exibir resultado de verificação com clareza.

### Etapa 7 --- Expansão

-   Autenticação e painel administrativo.
-   Protocolo de incidentes.
-   LINA Shield.
-   Laboratório de segurança.
-   Monitoramento, testes de carga controlados e documentação final.

------------------------------------------------------------------------

## 9. Segurança e boas práticas desde o início

-   Nunca armazenar senhas em texto puro.
-   Utilizar hash de senha apropriado, como Argon2id.
-   Não versionar arquivos `.env`.
-   Criar `.env.example` sem segredos reais.
-   Não colocar chaves privadas no frontend.
-   Não armazenar chave privada de assinatura no banco.
-   Validar todas as entradas no backend.
-   Implementar autorização no servidor, não apenas esconder botões no
    frontend.
-   Utilizar consultas parametrizadas por meio do ORM.
-   Registrar ações administrativas relevantes.
-   Limitar requisições em endpoints públicos.
-   Não retornar informações sensíveis em erros.
-   Configurar CORS apenas para origens necessárias.
-   Usar HTTPS em ambientes publicados.
-   Criar testes automatizados para autenticação, autorização, validação
    e assinatura.
-   Fazer testes ofensivos e de carga somente no laboratório próprio ou
    em ambiente autorizado.

------------------------------------------------------------------------

## 10. Próxima tarefa imediata

**Não começar ainda o LINA Shield nem o laboratório.** Primeiro,
concluir a infraestrutura básica.

A próxima sessão de desenvolvimento deve começar verificando: 1. Se
Python, Node.js, npm e PostgreSQL estão instalados. 2. Se a pasta
`C:\Projetos\LINA` foi criada. 3. Se o ambiente virtual Python foi
criado e ativado. 4. Se as dependências do FastAPI foram instaladas. 5.
Se o banco `lina_db` foi criado no PostgreSQL.

Em seguida, implementar a conexão SQLAlchemy com PostgreSQL, usando
variáveis de ambiente e um usuário de banco com permissões limitadas.
Criar um endpoint `/health` e testar a conexão real com o banco.

**Instrução para a IA que receber este documento:** continue o projeto a
partir do estado descrito aqui. Oriente passo a passo, forneça comandos
compatíveis com Windows/PowerShell e arquivos completos quando
necessário. Não presuma que uma etapa foi concluída sem confirmação do
usuário. Explique brevemente a finalidade de cada arquivo e comando,
valide cada etapa antes de avançar e evite reescrever partes já
funcionais sem necessidade.
