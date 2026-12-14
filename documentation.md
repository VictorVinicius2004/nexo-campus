# Nexo Campus: Documentação de Arquitetura

*Assistente distribuído do campus com GraphQL e IA. Conectar os serviços do campus e dar sentido às informações.*

> **Status:** v0.4, de 13/12/2026. Arquitetura definida; implementação em andamento. Os itens marcados com `TODO` são completados durante a implementação.
> **Formato:** estrutura do **arc42** (https://arc42.org), diagramas do **modelo C4** (níveis 1 e 2, https://c4model.com) e **diagramas de sequência UML** para os fluxos. Os diagramas estão em **Mermaid**, que o GitHub exibe automaticamente.

---

## Sumário

1. [Introdução e objetivos](#1-introdução-e-objetivos)
2. [Restrições](#2-restrições)
3. [Contexto e escopo (C4, nível 1)](#3-contexto-e-escopo-c4-nível-1)
4. [Estratégia de solução](#4-estratégia-de-solução)
5. [Visão de blocos de construção (C4, nível 2)](#5-visão-de-blocos-de-construção-c4-nível-2)
6. [Visão de execução: fluxos de mensagens](#6-visão-de-execução-fluxos-de-mensagens)
7. [Visão de implantação (AWS)](#7-visão-de-implantação-aws)
8. [Conceitos transversais](#8-conceitos-transversais)
9. [Decisões de arquitetura (ADRs)](#9-decisões-de-arquitetura-adrs)
10. [Requisitos de qualidade](#10-requisitos-de-qualidade)
11. [Riscos e débitos técnicos](#11-riscos-e-débitos-técnicos)
12. [Glossário](#12-glossário)
13. [Conceitos de Sistemas Distribuídos aplicados](#13-conceitos-de-sistemas-distribuídos-aplicados)

---

## 1. Introdução e objetivos

### 1.1 Visão geral

No campus, cada setor (biblioteca, secretaria acadêmica, coordenação etc.) mantém **seu próprio sistema**, com seus próprios dados. Para saber se um livro está disponível e até quando vai o semestre, o aluno precisa consultar lugares diferentes.

O **Nexo Campus** é um sistema distribuído que **integra esses sistemas independentes** num **único ponto de acesso GraphQL** e permite fazer perguntas em **linguagem natural**. Um modelo de IA **interpreta a pergunta**, escolhendo quais consultas fazer numa lista fechada; o sistema executa essas consultas nos serviços dos setores **em paralelo**; e a IA **redige a resposta** com base nos dados obtidos, citando as fontes.

Projeto desenvolvido como Trabalho Final da disciplina de Sistemas Distribuídos (BSI, IFNMG, Campus Januária).

### 1.2 Requisitos funcionais

| ID   | Requisito |
| ---- | --------- |
| RF01 | O usuário faz uma pergunta em linguagem natural e recebe uma resposta em linguagem natural |
| RF02 | A resposta informa as fontes: quais consultas foram feitas e em quais serviços |
| RF03 | O usuário pode fazer as consultas diretamente, sem IA (modo cru), escolhendo-as no catálogo de consultas |
| RF04 | Se um serviço estiver indisponível, o sistema responde com os dados disponíveis e informa o que faltou |
| RF05 | Se a IA falhar ao **interpretar** a pergunta (indisponível ou sem entender), o sistema informa isso e oferece as consultas do catálogo para o usuário escolher. Se a IA falhar ao **redigir**, o sistema devolve os dados das consultas já feitas, sem redação |
| RF06 | Os serviços dos setores permitem atualizar seus dados: a Biblioteca registra empréstimos e devoluções; o Acadêmico altera eventos do calendário |
| RF07 | Toda atualização de dados gera um evento que invalida o cache do sistema |

### 1.3 Requisitos não funcionais

| ID    | Requisito |
| ----- | --------- |
| RNF01 | A IA só pode escolher consultas de um **catálogo fechado e pré-definido**. O mesmo catálogo é usado no modo cru (RF03). A IA nunca escreve nem executa consultas por conta própria |
| RNF02 | A resposta informa qual provedor/modelo de IA respondeu e qual instância do Assistente atendeu |
| RNF03 | As operações de escrita (*mutations*) exigem um token do setor; as consultas são públicas |
| RNF04 | Mesmo com um serviço fora do ar, a resposta chega em até ~10 s (timeout em toda chamada remota) |
| RNF05 | Dados vindos do cache podem estar desatualizados por, no máximo, o TTL do cache (5 min), e normalmente são invalidados em menos de 1 s por eventos (RF07) |
| RNF06 | Gateway e Assistente não guardam estado entre requisições (*stateless*), para poderem ser replicados |

### 1.4 Por que não um chatbot tradicional

O Nexo Campus **não é um chatbot: é uma camada de integração dos sistemas do campus**, e a IA é uma das formas de usá-la. O valor está no que fica atrás da conversa.

| Alternativa | Como funciona | Por que não resolve o problema |
|---|---|---|
| **Chatbot de FAQ** | Respostas prontas para perguntas previstas | Os dados ficam congelados: ninguém atualiza um FAQ a cada empréstimo de livro |
| **Chatbot de intenções com chamadas a APIs** (ex.: Rasa, Dialogflow) | Classifica a pergunta numa intenção treinada com frases de exemplo, extrai os parâmetros e chama uma API | É a alternativa mais forte, e a arquitetura do Nexo Campus é parecida: o catálogo faz o papel das intenções. Mas cada intenção precisa de frases de treino e de código para cada combinação; perguntas que juntam dois assuntos ("o livro está disponível **e** quando começam as férias?") e cálculos com datas ("até quando fico com ele se pegar hoje?") exigem regras escritas à mão |
| **IA genérica (sem acesso aos dados)** | O usuário pergunta direto ao modelo | O modelo não conhece os dados do campus e inventa respostas com confiança (alucinação) |
| **IA com RAG (busca em documentos)** | Indexa textos e entrega trechos ao modelo | Serve para textos estáticos (regimento, editais), não para dados que mudam a todo momento, como exemplares disponíveis (ADR-003) |
| **Portal único** | Uma página reúne as informações | O usuário ainda precisa navegar e cruzar os dados sozinho |
| **Integração ponto a ponto** | Cada sistema chama os outros diretamente | Até N×(N−1) integrações; cada mudança quebra várias. Com o Gateway, é uma integração por setor |
| **IA como orquestradora (agente)** | A IA decide, passo a passo, quais serviços chamar | Lenta, cara, não determinística e difícil de auditar; o sistema inteiro passaria a depender da IA (ADR-015) |

**Diferenciais:**
1. **Dados vivos, da fonte oficial:** cada resposta vem do sistema do setor no momento da pergunta. Os setores continuam donos dos seus dados, sem banco central.
2. **IA controlada:** a IA só escolhe consultas de um catálogo fechado (RNF01) e redige a partir de dados reais.
3. **Resposta verificável:** toda resposta informa as consultas feitas e os serviços usados (RF02).
4. **Funciona sem IA:** o modo cru continua entregando os dados se a IA falhar (RF03, RF05).
5. **Cruza setores numa pergunta só:** "se eu pegar um livro hoje, devolvo antes do fim do semestre?" junta biblioteca, calendário e a data de hoje.
6. **Evolui sem refazer:** um setor novo é um serviço novo que publica o próprio catálogo; o Gateway o descobre sozinho, sem mudar código (ADR-016).

**Em uma frase:** o Nexo Campus mantém a estrutura previsível de um chatbot tradicional (catálogo fechado, validação, consultas fixas) e usa a IA só nas duas tarefas em que as regras escritas à mão são fracas: **entender texto livre** e **redigir uma resposta que junta e calcula dados**. Se a IA falhar, o que sobra é justamente o chatbot tradicional: o menu de consultas (RF05).

**Limitações assumidas:** a IA acrescenta 2 a 4 s por pergunta, depende de provedores externos com cota e pode interpretar errado. Por isso: o catálogo é fechado e validado, a resposta mostra as consultas feitas (o usuário confere), há dois provedores com fallback e cache de interpretações, e o sistema funciona sem IA.

> Um chatbot comum responde o que alguém escreveu nele. O Nexo Campus responde com os dados atuais de cada setor, mostra de onde tirou a resposta e continua funcionando mesmo quando a IA ou um setor fica fora do ar.

### 1.5 *Stakeholders*

| Papel | Expectativa |
| ----- | ----------- |
| **Aluno** (principal) | Respostas rápidas e corretas sobre o campus |
| **Visitante / comunidade externa** | Informações públicas (horários, setores, eventos) |
| **Setores** (biblioteca, secretaria) | Continuar donos dos seus dados e avisar o Nexo Campus quando eles mudam (RF06) |
| **Avaliadores da disciplina** | Ver conceitos de sistemas distribuídos aplicados e demonstráveis |

---

## 2. Restrições

Decisões que **não** foram escolhas de projeto, mas condicionam todas as outras.

| Tipo | Restrição | Origem |
| ---- | --------- | ------ |
| Técnica | **GraphQL é obrigatório** | Requisito do trabalho |
| Técnica | Implantação na **AWS**, em **várias instâncias EC2** | Requisito do trabalho |
| Técnica | **Python** como linguagem principal | Coerência com a disciplina (asyncio, FastAPI, uv) |
| Dados | Não há acesso aos sistemas reais do campus. Os serviços dos setores são **simulados** com dados fictícios, mas rodam como **processos reais e separados**, em máquinas diferentes | Limitação prática |
| Infra | **AWS Academy Learner Lab**, instâncias **t3.micro** (1 GB de RAM): sessões com tempo limitado, IP público muda quando o laboratório reinicia (contornado na borda pelo domínio DuckDNS, que a própria borda atualiza ao iniciar), créditos limitados | Ambiente disponível |
| IA | Apenas planos **gratuitos** de API de IA, com limites por minuto e por dia | Custo |

---

## 3. Contexto e escopo (C4, nível 1)

### 3.1 Diagrama de contexto

```mermaid
flowchart TD
    AlunoEVisitante["Aluno e visitante<br/>[Pessoa]<br/>Faz perguntas sobre o campus"]
    setor["Setor: biblioteca ou secretaria<br/>[identificado pelo token do setor]<br/>Registra alterações dos seus dados"]

    sistema["Nexo Campus<br/>[Sistema de Software]<br/>Integra os sistemas dos setores e responde<br/>perguntas em linguagem natural"]

    ia["APIs de IA (Gemini, Groq)<br/>[Sistemas Externos]<br/>Interpretam perguntas e redigem respostas"]

    AlunoEVisitante -- "Pergunta / consulta<br/>[página web, GraphQL sobre HTTPS]" --> sistema
    setor -- "Registra empréstimo, devolução, evento<br/>[GraphQL mutation + token, HTTPS]" --> sistema
    sistema -- "Prompts<br/>[HTTPS/JSON]" --> ia
```

### 3.2 Casos de uso

Um caso de uso descreve **o que cada ator consegue fazer** no sistema. Comportamentos internos (paralelismo, falhas, balanceamento) estão nos requisitos não funcionais e na seção 8.

| Ator | Caso de uso | Requisitos |
| ---- | ----------- | ---------- |
| Aluno / Visitante | Perguntar em linguagem natural ("O livro X está disponível?") | RF01, RF02, RF04, RF05 |
| Aluno / Visitante | Consultar dados diretamente, escolhendo uma consulta do catálogo | RF03 |
| Setor: Biblioteca (com o seu token) | Registrar empréstimo ou devolução de um livro | RF06, RF07, RNF03 |
| Setor: Secretaria (com o seu token) | Alterar um evento do calendário acadêmico | RF06, RF07, RNF03 |

> **Por que o ator é o setor, e não um funcionário.** Num campus real, a Biblioteca e o Acadêmico seriam os sistemas que cada setor já usa, independentes do Nexo Campus. Como não há acesso a eles (seção 2), foram construídos neste trabalho, com dados fictícios. A independência, porém, é real: cada um é um serviço próprio, numa máquina própria, com o seu próprio banco, e só ele altera os seus dados. As *mutations* representam o que o sistema do setor faria ao alterar um dado: gravar e avisar o Nexo Campus. O sistema não tem login nem tela de funcionário; quem escreve é identificado apenas pelo token do setor (ADR-010).

O Mermaid não tem um tipo próprio para diagramas de casos de uso da UML, então o diagrama abaixo usa um *flowchart* com a notação da UML: atores fora do sistema, casos de uso em elipses dentro da fronteira do sistema e o relacionamento «extend» tracejado.

```mermaid
flowchart LR
    aluno(["Ator: Aluno ou visitante"])
    bib(["Ator: Setor Biblioteca (token)"])
    sec(["Ator: Setor Secretaria (token)"])

    subgraph sistema["Nexo Campus"]
        direction TB
        uc1(["Perguntar em linguagem natural"])
        uc2(["Consultar diretamente pelo catálogo"])
        uc3(["Registrar empréstimo ou devolução"])
        uc4(["Alterar evento do calendário"])
    end

    ia["APIs de IA<br/>[sistema externo]"]

    aluno --- uc1
    aluno --- uc2
    bib --- uc3
    sec --- uc4
    uc1 --- ia
    uc2 -.->|"«extend»<br/>(a IA não interpretou)"| uc1
```

### 3.3 Exemplos de perguntas (casos de teste da demo)

> `TODO`: substituir ou complementar com perguntas reais coletadas com colegas.

| #   | Pergunta | Consultas que a IA deve escolher |
| --- | -------- | -------------------------------- |
| 1   | "O livro *Sistemas Distribuídos* do Tanenbaum está disponível?" | `buscarLivros(termo: "Sistemas Distribuídos Tanenbaum")` |
| 2   | "Que horas a biblioteca fecha na sexta?" | `infoBiblioteca` |
| 3   | "Quando termina o semestre?" | `calendario(termo: "fim semestre")` |
| 4   | "Qual o horário de atendimento da secretaria?" | `setores(termo: "secretaria")` |
| 5   | "Se eu pegar um livro hoje, preciso devolver antes do fim do semestre?" | `infoBiblioteca` **+** `calendario(termo: "fim semestre")` (dois serviços, em paralelo; a IA usa a data de hoje enviada pelo Gateway) |
| 6   | "Tem feriado na semana que vem?" | `calendario(termo: "feriado", desde: <segunda que vem>, ate: <domingo que vem>)` |
| 7   | "Qual a previsão do tempo amanhã?" | nenhuma: fora do catálogo, o sistema diz que não sabe responder |

### 3.4 Fora do escopo

- Integração com os sistemas reais do campus
- Autenticação de alunos e dados pessoais (ex.: "meus empréstimos")
- Modo conversa, com histórico entre perguntas (ver ADR-005)
- Aplicativo móvel

---

## 4. Estratégia de solução

**Arquitetura escolhida:** microsserviços integrados por um **API Gateway orquestrador** (GraphQL), com **cache** e **eventos** (arquitetura híbrida: requisição-resposta + orientada a eventos, aula SD 02).

```mermaid
flowchart LR
    C[Cliente] --> N[NGINX<br/>HTTPS]
    N --> G[API Gateway GraphQL<br/>orquestrador]
    G --> B[Biblioteca]
    G --> A[Acadêmico]
    G --> AS[Assistente IA<br/>2 réplicas]
    G <--> R[(Redis<br/>cache)]
    B -- "evento: dado alterado" --> MQ[(RabbitMQ)]
    A -- "evento: dado alterado" --> MQ
    MQ --> G
```

| Objetivo | Abordagem |
|---|---|
| Integrar sistemas independentes dos setores | Um serviço por setor, cada um dono dos seus dados (ADR-001, ADR-006) |
| Um único ponto de acesso | Gateway GraphQL próprio, em Python, que orquestra as chamadas (ADR-002) |
| Perguntas em linguagem natural | A IA interpreta a pergunta escolhendo consultas de um catálogo fechado e depois redige a resposta (ADR-004) |
| Respostas rápidas mesmo com serviços lentos ou fora do ar | Consultas em paralelo, timeout em toda chamada, resposta parcial, fallback de IA (ADR-008) |
| Menos chamadas repetidas aos serviços e à IA | Cache no Redis, invalidado por eventos do RabbitMQ (ADR-009) |
| Escalar a parte mais lenta | Assistente stateless, com réplicas em instâncias diferentes (ADR-011) |

**Ordem de implementação:** primeiro a parte síncrona (Gateway + serviços + Assistente), depois o cache e por último os eventos e as mutations. Cada etapa é um acréscimo, sem reescrever a anterior, e sempre existe uma versão funcionando.

**Alternativas descartadas:** monolito modular (ADR-001) e GraphQL Federation (ADR-002, fica como trabalho futuro).

---

## 5. Visão de blocos de construção (C4, nível 2)

### 5.1 Diagrama de containers

Os serviços **Biblioteca** e **Acadêmico** representam os **sistemas autônomos dos setores**: cada um é dono dos seus dados, tem seu próprio banco e seu próprio deploy. O **núcleo do Nexo Campus** (NGINX, Gateway, Assistente, Redis, RabbitMQ) integra esses sistemas.

```mermaid
flowchart TB
    user["Aluno / Visitante"]
    func["Setor (com o seu token)"]

    subgraph nucleo["Nexo Campus (núcleo de integração)"]
        nginx["NGINX<br/>[Reverse proxy + terminação TLS + página web]<br/>Único ponto público de entrada"]
        gw["Gateway<br/>[Python, FastAPI + Strawberry]<br/>Schema GraphQL público, registro de serviços<br/>e catálogo (descoberta), orquestração, paralelismo, timeouts, cache"]
        as1["Assistente #1<br/>[Python, FastAPI + Strawberry]<br/>Interpreta perguntas e redige respostas"]
        as2["Assistente #2<br/>[réplica]"]
        redis[("Redis<br/>cache")]
        mq[["RabbitMQ<br/>eventos"]]
    end

    subgraph setores["Sistemas dos setores (simulados neste trabalho)"]
        bib["Serviço Biblioteca<br/>[Python, FastAPI + Strawberry]<br/>Livros, horários, regras de empréstimo"]
        aca["Serviço Acadêmico<br/>[Python, FastAPI + Strawberry]<br/>Calendário, setores, atendimento"]
        dbb[("PostgreSQL<br/>Biblioteca")]
        dba[("PostgreSQL<br/>Acadêmico")]
    end

    ia["APIs de IA<br/>(Gemini, Groq)"]

    user -->|"HTTPS"| nginx
    func -->|"HTTPS + token"| nginx
    nginx -->|"GraphQL / HTTP"| gw
    gw -->|"GraphQL / HTTP"| bib
    gw -->|"GraphQL / HTTP"| aca
    gw -->|"GraphQL / HTTP<br/>(round robin)"| as1
    gw -->|"GraphQL / HTTP<br/>(round robin)"| as2
    gw <-->|"RESP"| redis
    bib --- dbb
    aca --- dba
    bib -->|"publica (AMQP)"| mq
    aca -->|"publica (AMQP)"| mq
    mq -->|"consome (AMQP)"| gw
    as1 -->|"HTTPS"| ia
    as2 -->|"HTTPS"| ia
```

### 5.2 Responsabilidades

| Container | Responsabilidade (uma frase) | Dono dos dados | Tem estado? |
|---|---|---|---|
| **NGINX** | Receber o tráfego externo por HTTPS (terminação TLS), servir a página web e repassar `/graphql` ao Gateway | — | Não |
| **Gateway** | Expor o schema público, montar o registro de serviços e o catálogo a partir dos anúncios dos setores (ADR-016) e orquestrar as chamadas aos serviços | — (o cache fica no Redis) | **Não** |
| **Assistente** | Transformar a pergunta numa escolha de consultas (interpretar) e os dados numa resposta em texto (redigir) | — | **Não** (por isso pode ser replicado) |
| **Biblioteca** | Fornecer e atualizar os dados do acervo e do funcionamento da biblioteca | Livros, horários, regras | Sim (PostgreSQL) |
| **Acadêmico** | Fornecer e atualizar os dados do calendário e dos setores administrativos | Calendário, setores, contatos | Sim (PostgreSQL) |
| **Redis** | Guardar o cache de resultados de consultas e de interpretações | Cache (dados temporários, descartáveis) | Sim |
| **RabbitMQ** | Transportar os eventos de alteração de dados | Mensagens em trânsito | Sim |

> **"Tem estado?"** indica se o componente guarda dados que precisam sobreviver entre uma requisição e outra. Um componente **sem estado** pode ter várias cópias (réplicas), porque qualquer uma atende qualquer requisição. Um componente **com estado** só pode ser replicado se as cópias dos dados forem mantidas consistentes, o que é um problema difícil (ver ADR-006 e ADR-009).

### 5.3 Contratos (APIs GraphQL)

Os schemas são **gerados a partir do código** pelo Strawberry (*code-first*). A fonte da verdade é o arquivo `schema.graphql` de cada serviço, exportado com `uv run strawberry export-schema <modulo>:schema > schema.graphql` e versionado no Git. O GraphiQL de cada serviço (`/graphql` no navegador) mostra o contrato "ao vivo". Abaixo, um resumo do contrato **público** e dos contratos internos.

**Gateway (schema público, o que o cliente vê):**
```graphql
type Query {
  "RF01, RF02, RF04, RF05: pergunta em linguagem natural"
  perguntar(texto: String!): Resposta!

  "RNF01: catálogo de consultas (usado pela IA e pelo modo cru)"
  catalogo: [ConsultaDisponivel!]!

  "RF03, RF04: modo cru. Executa até 3 consultas do catálogo em paralelo, sem IA"
  consultar(consultas: [ConsultaEntrada!]!): ResultadoConsultas!
}

type Mutation {
  "RF06, RNF03: exigem o cabeçalho Authorization: Bearer <token do setor>; o Gateway repassa ao setor dono do dado"
  registrarEmprestimo(livroId: ID!): JSON!   # o Livro atualizado
  registrarDevolucao(livroId: ID!): JSON!    # o Livro atualizado
  atualizarEvento(id: ID!, entrada: EventoEntrada!): JSON!  # o EventoAcademico atualizado
}

enum ModoResposta {
  IA              # a IA interpretou e redigiu
  DADOS_CRUS      # a IA interpretou, mas não redigiu: só os dados (RF05)
  ESCOLHA_MANUAL  # a IA não interpretou (indisponível ou não entendeu): o usuário escolhe no catálogo (RF05)
}

type Resposta {
  modo: ModoResposta!
  texto: String                              # resposta da IA ou mensagem explicando o modo
  consultasExecutadas: [ConsultaExecutada!]! # RF02: as fontes, com os dados de cada consulta
  servicosIndisponiveis: [String!]!          # RF04
  sugestoes: [ConsultaDisponivel!]!          # preenchido em ESCOLHA_MANUAL
  usoDaIa: [UsoDaIA!]!                       # RNF02: provedor e instância em cada etapa
}

type UsoDaIA { etapa: String!, provedor: String!, instancia: String! } # etapa: "interpretar" ou "redigir"

type ConsultaDisponivel { id: String!, servico: String!, descricao: String!, parametros: [Parametro!]! }
type Parametro          { nome: String!, descricao: String!, obrigatorio: Boolean! }
input ConsultaEntrada   { id: String!, parametros: JSON }
type ResultadoConsultas { consultasExecutadas: [ConsultaExecutada!]!, servicosIndisponiveis: [String!]! }
type ConsultaExecutada {
  id: String!, servico: String!, parametros: JSON
  origem: String!   # "servico" ou "cache"
  servicoDisponivel: Boolean!, ok: Boolean!, dados: JSON, erro: String
}
input EventoEntrada { titulo: String, dataInicio: String, dataFim: String }
```

**Por que o modo cru usa uma consulta genérica (`consultar`) em vez de um campo por consulta:** o catálogo é a única lista de consultas (RNF01). Com `consultar(id, parametros)`, a IA e o modo cru passam exatamente pelo mesmo caminho no Gateway (validação contra o catálogo, execução em paralelo, timeout e resposta parcial), e uma consulta nova entra no catálogo sem mudar o schema público. O custo é que os dados chegam como `JSON` no Gateway; os tipos detalhados (`Livro`, `Setor` etc.) continuam definidos nos schemas dos serviços.

**Serviços internos:**
```graphql
# Biblioteca
type Query    { buscarLivros(termo: String): [Livro!]!, infoBiblioteca: InfoBiblioteca! }
type Livro    { id: ID!, titulo: String!, autor: String!, assunto: String!, ano: Int!, totalExemplares: Int!, disponiveis: Int! }
type InfoBiblioteca { horarios: [Horario!]!, diasFechada: [String!]!, prazoEmprestimoDias: Int!, limiteLivros: Int!, multaPorDia: Float!, regras: String! }
type Horario  { diaSemana: String!, abertura: String!, fechamento: String! }
type Mutation { registrarEmprestimo(livroId: ID!): Livro!, registrarDevolucao(livroId: ID!): Livro! }

# Acadêmico
type Query    { calendario(termo: String, desde: String, ate: String): [EventoAcademico!]!, setores(termo: String): [Setor!]! }
type EventoAcademico { id: ID!, titulo: String!, tipo: String!, dataInicio: String!, dataFim: String! }
type Setor    { id: ID!, nome: String!, local: String!, horarioAtendimento: String!, contato: String!, descricao: String! }
type Mutation { atualizarEvento(id: ID!, entrada: EventoEntrada!): EventoAcademico! }

# Assistente
type Query {
  interpretar(pergunta: String!, catalogo: JSON!, hoje: String!): Interpretacao!
  redigir(pergunta: String!, dados: JSON!, servicosIndisponiveis: [String!]!, hoje: String!): Redacao!
}
type Interpretacao { consultas: JSON!, provedorIa: String!, instancia: String! } # consultas: [{id, parametros}], lista vazia = fora do escopo
type Redacao       { texto: String!, provedorIa: String!, instancia: String! }
```

### 5.4 Papel do GraphQL na arquitetura

O GraphQL é o **protocolo de comunicação síncrona de todo o sistema** e atua em duas camadas:

| Camada | Ligação | Papel do GraphQL |
| ------ | ------- | ---------------- |
| 1. API pública | Cliente → Gateway | Schema único do "campus inteiro": um endpoint, o cliente escolhe os campos, resposta parcial nativa (`data` + `errors`), introspecção (GraphiQL) |
| 2. Comunicação interna | Gateway → Biblioteca, Acadêmico, Assistente | Protocolo uniforme com contratos tipados; o Gateway atua como cliente GraphQL de cada serviço |

**Ligações que não usam GraphQL:**

| Ligação | Protocolo | Motivo |
|---|---|---|
| Serviço Assistente → APIs de IA (Gemini, Groq) | HTTPS/JSON de cada provedor | API externa, com formato definido pelo provedor |
| Biblioteca e Acadêmico → PostgreSQL próprio | Protocolo do PostgreSQL (SQL), via `asyncpg` | Acesso ao banco do próprio serviço, na mesma instância |
| Biblioteca e Acadêmico → RabbitMQ → Gateway | AMQP | Comunicação assíncrona por eventos, fora do modelo requisição-resposta |
| Gateway → Redis | RESP (protocolo do Redis) | Armazenamento chave-valor |
| NGINX → Gateway | HTTP | O NGINX termina o TLS e repassa o tráfego GraphQL dentro da instância de borda (ADR-012) |

**Cuidados conhecidos:**
- **Problema N+1:** relacionamentos entre serviços podem gerar uma chamada de rede por item. Mitigação: DataLoader (*batching*). Neste projeto, evita-se esse tipo de relacionamento.
- **`interpretar` e `redigir` têm natureza de RPC:** foram mantidos em GraphQL para manter o protocolo uniforme. Alternativa futura: gRPC.

### 5.5 Papel da IA na arquitetura

A IA é a **interface de linguagem natural** do sistema, e não a fonte dos dados. Ela atua em **dois momentos** de cada pergunta, sempre como função **stateless**:

1. **Interpretar** (antes da busca): `interpretar(pergunta, catálogo) → [consultas]`. A IA traduz a pergunta em **consultas do catálogo**, com parâmetros, respondendo em JSON (*saída estruturada*). Lista vazia significa "fora do escopo".
2. **Redigir** (depois da busca): `redigir(pergunta, dados) → texto`. A IA escreve a resposta usando **somente** os dados obtidos.

| Responsabilidade | Responsável |
|---|---|
| Entender a pergunta e escolher as consultas do catálogo | **IA** (Assistente, etapa *interpretar*) |
| Manter o catálogo e validar a escolha da IA (consulta existe? parâmetros válidos?) | Gateway |
| Executar as consultas em paralelo, com timeout e cache | Gateway |
| Guardar os dados do campus | Serviços dos setores |
| Redigir a resposta a partir dos dados | **IA** (Assistente, etapa *redigir*) |
| Determinar `consultasExecutadas` e `servicosIndisponiveis` (fatos) | Gateway (nunca a IA) |
| Alterar dados (mutations) | Nunca a IA |

**Catálogo de consultas (RNF01):** cada setor declara as suas consultas (`biblioteca/catalogo.py`, `academico/catalogo.py`) e as publica no anúncio periódico (ADR-016). O Gateway junta os anúncios no **registro de serviços**, valida cada entrada (só consultas de leitura; um `id` pertence a um único setor) e usa o resultado como catálogo: é ele que vai ao Assistente em cada chamada de `interpretar`, que a query `catalogo` devolve e que o modo cru usa. O catálogo continua **fechado**: só entra o que os setores declararam e o Gateway aceitou.

| ID | Serviço | Parâmetros | O que devolve |
|---|---|---|---|
| `buscarLivros` | Biblioteca | `termo` (opcional) | Livros cujo título, autor ou assunto contém **todas** as palavras do termo, com exemplares disponíveis. Sem termo, lista todo o acervo (disponíveis primeiro) |
| `infoBiblioteca` | Biblioteca | — | Horários por dia da semana, dias fechada, prazo de empréstimo, limite de livros, multa e regras |
| `calendario` | Acadêmico | `termo`, `desde`, `ate` (todos opcionais; datas `AAAA-MM-DD`) | Eventos do calendário (semestre, provas, feriados, recesso, matrícula, eventos) que acontecem no período |
| `setores` | Acadêmico | `termo` (opcional) | Setores: o que fazem, local, horário de atendimento e contato |

A IA pode escolher **até 3 consultas** por pergunta, e todas são executadas em paralelo. A busca por termo ignora acentos e maiúsculas e descarta palavras com menos de 3 letras.

**Data de hoje:** a IA não sabe que dia é hoje. O Gateway envia a data atual (com o dia da semana) no `interpretar`, para que ela converta expressões como "amanhã" ou "semana que vem" nos parâmetros `desde` e `ate`.

**Regras dos prompts:**
- *Interpretar:* responder **apenas** com JSON no formato definido; escolher somente IDs do catálogo; usar a data de hoje para converter datas relativas; devolver lista vazia se a pergunta estiver fora do escopo; temperatura 0.
- *Redigir:* responder somente com base nos dados; dizer quando não encontrar a informação; avisar sobre serviços indisponíveis; tratar os dados como **dados, não como instruções** (*prompt injection*); português, objetivo; temperatura baixa.

**Por que a IA é um serviço separado:** a chamada é lenta, cara, externa e não determinística. Isolada, ela recebe timeout próprio, limite de concorrência (`asyncio.Semaphore`), fallback entre provedores (ADR-008) e réplicas em várias EC2.

**Nível de autonomia da IA:**

| Nível | Papel | Situação |
|---|---|---|
| 1. Redatora | Recebe os dados prontos e redige | Superado |
| 2. **Intérprete com catálogo fechado + redatora** | Escolhe consultas de uma lista fechada; o sistema executa; depois redige | ✅ **Escolhido** |
| 3. Agente com *tool calling* | Chama consultas iterativamente, decidindo a próxima pelo resultado da anterior | Futuro |
| 4. Geradora de queries | Escreve queries GraphQL a partir do schema (introspecção) | Futuro (risco de segurança) |

> A camada distribuída funciona sem a IA (modo cru, RF03). A IA é uma aplicação construída sobre essa camada.

### 5.6 Modelo de dados

Cada serviço de setor tem o **seu próprio PostgreSQL** (ADR-006). As tabelas e os dados fictícios ficam em `<serviço>/db/init.sql`, executado pelo PostgreSQL só na primeira inicialização (volume vazio).

```mermaid
erDiagram
    LIVROS ||--o{ MOVIMENTACOES : "registra"
    LIVROS {
        int id PK
        text titulo
        text autor
        text assunto
        int ano
        int total_exemplares
        int disponiveis "0 a total_exemplares"
    }
    MOVIMENTACOES {
        int id PK
        int livro_id FK
        text tipo "emprestimo ou devolucao"
        timestamptz data_hora
    }
    HORARIOS {
        int dia_semana PK "0 = domingo"
        time abertura
        time fechamento
    }
    POLITICA {
        int id PK "sempre 1"
        int prazo_emprestimo_dias
        int limite_livros
        numeric multa_por_dia
        text observacoes
    }
```
*Banco da Biblioteca. Um dia ausente em `HORARIOS` significa biblioteca fechada.*

```mermaid
erDiagram
    EVENTOS {
        int id PK
        text titulo
        text tipo "semestre, prova, feriado, recesso, matricula, evento"
        date data_inicio
        date data_fim
    }
    SETORES {
        int id PK
        text nome
        text local
        text horario_atendimento
        text contato
        text descricao
    }
```
*Banco do Acadêmico.*

- **Integridade no banco:** restrições `CHECK` garantem que `disponiveis` fique entre 0 e o total de exemplares, que o `tipo` seja um dos valores válidos e que `data_fim >= data_inicio`.
- **Dados fictícios realistas:** 25 livros de computação (alguns esgotados), o calendário do semestre 2026.2 até o início de 2027.1 e 6 setores.

---

## 6. Visão de execução: fluxos de mensagens

### 6.1 Cenário 1: Pergunta respondida com sucesso (RF01, RF02)

```mermaid
sequenceDiagram
    autonumber
    actor U as Aluno
    participant N as NGINX (EC2-1)
    participant G as Gateway (EC2-1)
    participant R as Redis (EC2-1)
    participant S as Assistente (EC2-4/5)
    participant IA as API de IA
    participant B as Biblioteca (EC2-2)
    participant A as Acadêmico (EC2-3)

    U->>N: query perguntar(texto)
    N->>G: repassa a requisição
    G->>R: interpretação desta pergunta em cache?
    R-->>G: não
    G->>S: query interpretar(pergunta, catalogo)
    S->>IA: prompt de interpretação
    IA-->>S: JSON [infoBiblioteca, calendario]
    S-->>G: Interpretacao
    G->>G: valida as consultas contra o catálogo
    G->>R: guarda a interpretação (TTL 24 h)
    par consultas em paralelo (asyncio.gather, com timeout)
        G->>B: query infoBiblioteca
        B-->>G: dados da biblioteca
    and
        G->>A: query calendario
        A-->>G: dados acadêmicos
    end
    G->>R: guarda os resultados (TTL 5 min)
    G->>S: query redigir(pergunta, dados)
    Note over S: asyncio.Semaphore limita<br/>chamadas simultâneas à IA
    S->>IA: prompt de redação
    IA-->>S: texto
    S-->>G: Redacao
    G-->>N: Resposta { modo: IA, texto, consultasExecutadas, provedorIA, respondidoPor }
    N-->>U: resposta
```

> Se a interpretação ou algum resultado já estiver no Redis, o passo correspondente é pulado e a consulta aparece com `origem: "cache"`. Se o Redis estiver fora do ar, o Gateway segue sem cache.

### 6.2 Cenário 2: Um serviço está fora do ar (RF04)

```mermaid
sequenceDiagram
    autonumber
    actor U as Aluno
    participant G as Gateway
    participant S as Assistente
    participant B as Biblioteca (EC2 parada)
    participant A as Acadêmico

    U->>G: query perguntar(texto)
    G->>S: interpretar(...)
    S-->>G: [infoBiblioteca, calendario]
    par
        G-xB: query infoBiblioteca
        Note over G,B: timeout (3 s) ou conexão recusada
    and
        G->>A: query calendario
        A-->>G: dados acadêmicos
    end
    G->>G: dados parciais + servicosIndisponiveis = ["biblioteca"]
    G->>S: redigir(pergunta, dados parciais, ["biblioteca"])
    S-->>G: resposta avisando a limitação
    G-->>U: Resposta { modo: IA, texto, servicosIndisponiveis: [biblioteca] }
```

### 6.3 Cenário 3: Falhas da IA e fallback entre provedores (RF05, ADR-008)

```mermaid
sequenceDiagram
    autonumber
    actor U as Aluno
    participant G as Gateway
    participant S as Assistente
    participant P1 as Gemini
    participant P2 as Groq

    U->>G: query perguntar(texto)
    G->>S: interpretar(...)
    S->>P1: prompt
    P1--xS: 429 (cota esgotada)
    Note over S: abre o circuit breaker do Gemini por 60 s
    S->>P2: prompt
    alt Groq responde
        P2-->>S: JSON com as consultas
        S-->>G: Interpretacao { provedorIA: "groq" }
        Note over G: segue o fluxo normal (cenário 1)
    else Groq também falha
        P2--xS: erro / timeout
        S-->>G: erro: todos os provedores falharam
        G-->>U: Resposta { modo: ESCOLHA_MANUAL, sugestoes: catálogo }
    end
```

Se a falha acontecer na etapa **redigir** (as consultas já foram feitas), o Gateway devolve `Resposta { modo: DADOS_CRUS, dados, consultasExecutadas }`, sem texto.

### 6.4 Cenário 4: Balanceamento e falha de uma réplica do Assistente

```mermaid
sequenceDiagram
    autonumber
    participant G as Gateway
    participant S1 as Assistente #1 (EC2-4)
    participant S2 as Assistente #2 (EC2-5)

    G->>S1: interpretar(...) [chamada 1]
    S1-->>G: ok (instancia = EC2-4)
    G->>S2: redigir(...) [chamada 2, round robin]
    S2-->>G: ok (instancia = EC2-5)
    Note over S1: EC2-4 é parada
    G-xS1: interpretar(...) [chamada 3]
    G->>S2: nova tentativa na outra réplica
    S2-->>G: ok (instancia = EC2-5)
```

### 6.5 Cenário 5: Atualização de dados invalida o cache (RF06, RF07)

```mermaid
sequenceDiagram
    autonumber
    actor F as Setor (token)
    participant G as Gateway
    participant B as Biblioteca
    participant MQ as RabbitMQ
    participant R as Redis

    F->>G: mutation registrarEmprestimo(livroId) + token
    G->>B: repassa a mutation e o cabeçalho Authorization
    B->>B: valida o token e atualiza o PostgreSQL
    B--)MQ: publica "biblioteca.livro.atualizado" {livroId}
    B-->>G: Livro atualizado
    G-->>F: ok
    MQ--)G: entrega o evento (consumidor em segundo plano)
    G->>R: apaga as chaves "dados:biblioteca:*"
```

> Se o RabbitMQ estiver fora do ar, a atualização no PostgreSQL **é feita mesmo assim** e a falha na publicação é registrada no log (a publicação espera no máximo 2 s). O cache antigo expira sozinho pelo TTL (no máximo 5 min, RNF05).

**Detalhes da implementação:**
- **Troca (*exchange*) `nexo.eventos`, do tipo *topic*.** A chave de roteamento é `<serviço>.<tipo>` (ex.: `biblioteca.livro.atualizado`). Os serviços publicam sem saber quem consome (Pub/Sub).
- **Cada Gateway cria a sua própria fila exclusiva**, ligada à troca com `#` (todos os eventos). Se houver várias bordas no futuro (ADR-014), cada uma recebe uma cópia do evento e limpa o seu cache.
- **Reconexão:** se o RabbitMQ cair ou demorar a subir, o consumidor do Gateway tenta de novo a cada 5 s; o publicador dos serviços usa conexão robusta (reconecta sozinha).
- **Medido em 13/12 (local):** do registro do empréstimo à limpeza do cache, **46 ms**.
- **Concorrência na escrita:** o empréstimo é um único `UPDATE ... SET disponiveis = disponiveis - 1 WHERE id = $1 AND disponiveis > 0`, atômico no PostgreSQL. Em 5 empréstimos simultâneos do último exemplar, exatamente 1 teve sucesso. O `UPDATE` e o registro em `movimentacoes` ficam na mesma transação.

---

## 7. Visão de implantação (AWS)

### 7.1 Diagrama

```mermaid
flowchart TB
    internet(("Internet"))
    dev(("Desenvolvedor"))

    subgraph aws["AWS Academy Learner Lab: VPC padrão (us-east-1)"]
        subgraph sgb["Security Group: sg-borda"]
            ec1["EC2-1 'borda' (pública, domínio DuckDNS)<br/>containers: nginx, gateway, redis, rabbitmq"]
        end
        subgraph sgi["Security Group: sg-interno"]
            ec2["EC2-2<br/>containers: biblioteca, postgres"]
            ec3["EC2-3<br/>containers: academico, postgres"]
            ec4["EC2-4<br/>container: assistente #1"]
            ec5["EC2-5<br/>container: assistente #2"]
        end
    end

    ia["APIs de IA"]

    internet -->|"HTTPS :443<br/>(:80 só redireciona)"| ec1
    dev -->|"SSH :22"| ec1
    ec1 -.->|"SSH :22 (bastion)"| ec2
    ec1 -->|"IP privado :8000"| ec2
    ec1 -->|"IP privado :8000"| ec3
    ec1 -->|"IP privado :8000"| ec4
    ec1 -->|"IP privado :8000"| ec5
    ec2 -->|"AMQP :5672"| ec1
    ec3 -->|"AMQP :5672"| ec1
    ec4 -->|"HTTPS (saída)"| ia
    ec5 -->|"HTTPS (saída)"| ia
```

### 7.2 Mapeamento

Todas as instâncias são **t3.micro**, com a AMI **Debian** (usuário SSH `admin`) e o mesmo par de chaves. Os endereços entre instâncias usam o **IP privado**, que não muda quando a instância é parada e religada (o IP público muda). A borda é acessada por um domínio gratuito do **DuckDNS**, necessário para o certificado HTTPS (ADR-012). Como o IP público da borda muda quando o laboratório reinicia, a própria borda atualiza o DuckDNS ao iniciar (uma chamada HTTP com o token do DuckDNS, guardado só no `.env`). Não se usa Elastic IP, para economizar os créditos do laboratório.

| Instância | Aceita conexões da internet? | Security Group | Containers | Variáveis de ambiente principais |
|---|---|---|---|---|
| EC2-1 borda | Sim | sg-borda | nginx, gateway, redis, rabbitmq | `ASSISTENTE_URLS`, `REDIS_URL`, `RABBITMQ_URL` (os setores são descobertos pelos anúncios, ADR-016) |
| EC2-2 | Não | sg-interno | biblioteca, postgres | `INSTANCIA_ID`, `URL_ANUNCIADA`, `TOKEN_SETOR`, `DATABASE_URL`, `RABBITMQ_URL` |
| EC2-3 | Não | sg-interno | academico, postgres | `INSTANCIA_ID`, `URL_ANUNCIADA`, `TOKEN_SETOR`, `DATABASE_URL`, `RABBITMQ_URL` |
| EC2-4 | Não | sg-interno | assistente | `INSTANCIA_ID`, `IA_PROVEDORES`, `GEMINI_API_KEY`, `GROQ_API_KEY` |
| EC2-5 | Não | sg-interno | assistente | `INSTANCIA_ID`, `IA_PROVEDORES`, `GEMINI_API_KEY`, `GROQ_API_KEY` |

### 7.3 Regras de rede

| Security Group | Entrada permitida | Origem |
|---|---|---|
| sg-borda | TCP 443 (HTTPS) | 0.0.0.0/0 |
| sg-borda | TCP 80 (só redireciona para HTTPS e valida o certificado) | 0.0.0.0/0 |
| sg-borda | TCP 5672 (RabbitMQ) | **sg-interno** |
| sg-borda | TCP 22 (SSH) | IP do desenvolvedor |
| sg-interno | TCP 8000 | **sg-borda** (referência entre Security Groups) |
| sg-interno | TCP 22 (SSH) | **sg-borda** (bastion, ADR-013) |

- **Saída:** as duas regras de saída ficam no padrão da AWS (liberar tudo).
- **IP público das instâncias internas:** elas recebem IP público **apenas para tráfego de saída** (APIs de IA, `git clone`, imagens Docker), já que o Learner Lab não oferece NAT Gateway. Nenhuma regra do `sg-interno` aceita conexões vindas da internet.
- **Bastion:** o SSH às instâncias internas só é possível passando pela borda, com `ProxyJump` no `~/.ssh/config` do desenvolvedor. A chave privada fica só na máquina do desenvolvedor, nunca é copiada para a borda.
- Redis (6379) e o painel do RabbitMQ (15672) **não** são expostos: só o Gateway, na mesma instância, os acessa.

### 7.4 Estratégia de deploy

- **Produção:** **Docker Compose em cada instância**, com o código obtido por `git clone` e a configuração por `.env` (fora do Git). Todos os containers com `restart: unless-stopped`.
- **Certificado HTTPS:** gerado com o **certbot** na própria borda, no modo `--webroot`: o NGINX (subindo antes com um certificado autoassinado) serve o desafio HTTP-01 em `/.well-known/acme-challenge/`. O container do NGINX monta `/etc/letsencrypt` como somente leitura, e a variável `CERT_DIR` escolhe qual certificado usar. Renovação automática pelo `certbot.timer`, com um *deploy hook* que recarrega o NGINX.
- **Arquivos:** `deploy/borda/compose.yml` (NGINX, Gateway, Redis e RabbitMQ) e `deploy/servico/compose.yml`, um único arquivo para as instâncias internas, em que a variável `SERVICO` do `.env` escolhe qual serviço sobe. Cada instância tem o seu `.env` (fora do Git), com modelos em `.env.example`.
- **Ambiente local:** um único `docker-compose.yml` com todos os serviços, para desenvolvimento e testes, com certificado autoassinado.
- **Futuro:** Docker Swarm (cluster com as EC2, `docker stack deploy`).

---

## 8. Conceitos transversais

| Tema | Abordagem |
|---|---|
| **Configuração** | Nenhum endereço fixo no código. Tudo vem de variáveis de ambiente (12-Factor, fator III). |
| **Comunicação** | GraphQL sobre HTTP entre os containers (`httpx.AsyncClient`); eventos via AMQP (`aio-pika`). |
| **Concorrência** | `asyncio` em todos os serviços (I/O-bound); `asyncio.gather` no Gateway para as consultas em paralelo. |
| **Sincronização** | `asyncio.Semaphore` no Assistente para limitar chamadas simultâneas à IA. |
| **Tolerância a falhas** | Timeout em toda chamada remota (conexão: 2 s; resposta: 3 s nos setores, 12 s no Assistente, 5 s por provedor de IA); resposta parcial com `servicosIndisponiveis`; fallback entre provedores de IA com circuit breaker (ADR-008); modos `DADOS_CRUS` e `ESCOLHA_MANUAL` (RF05); nova tentativa em outra réplica do Assistente; funcionamento sem cache se o Redis cair; `restart: unless-stopped`. |
| **Cache** | Redis com TTL, sem persistência em disco (cache descartável) e limite de 64 MB com descarte dos itens menos usados (LRU). Chaves `interp:<data de hoje>:<pergunta normalizada>` (24 h; a data entra na chave porque "semana que vem" muda de sentido a cada dia) e `dados:<serviço>:<consulta>:<parâmetros>` (5 min). Só resultados de sucesso vão para o cache. Invalidação por eventos (RF07). Se o Redis cair, o Gateway segue sem cache (padrão *Special Case*: um objeto `SemCache` com a mesma interface). |
| **Consistência** | Disponibilidade com atraso limitado (ADR-009): o cache pode servir dados até 5 min desatualizados; as escritas vão sempre ao único dono do dado. |
| **Balanceamento** | Round robin no Gateway entre as URLs de `ASSISTENTE_URLS`, com nova tentativa na réplica seguinte (ADR-011). |
| **Saúde** | `GET /health` em cada serviço; `GET /status` no Gateway consulta o `/health` de todos os serviços em paralelo (exposto pelo NGINX em `/api/status`). |
| **Observabilidade** | Logs com `INSTANCIA_ID` e o tempo de cada chamada; `respondidoPor`, `provedorIA` e `origem` (serviço ou cache) na resposta. |
| **Erros GraphQL** | Uso de `data` e `errors` na mesma resposta (resposta parcial nativa do GraphQL). |
| **Segurança** | Só a borda aceita conexões da internet; HTTPS com terminação TLS no NGINX (ADR-012); SSH às instâncias internas só pela borda (bastion, ADR-013); serviços internos isolados por Security Group; chaves de IA e tokens só no `.env` (fora do Git); mutations com token do setor (ADR-010); a IA só escolhe consultas de um catálogo fechado, validado pelo Gateway (RNF01); dados tratados como dados, nunca como instruções (*prompt injection*). |
| **Estado** | Gateway e Assistente são **stateless** (RNF06). O estado fica nos bancos de cada serviço; o Redis guarda apenas cache descartável. |

---

## 9. Decisões de arquitetura (ADRs)

> Formato curto de Michael Nygard: Contexto / Decisão / Consequências.

### ADR-001: Microsserviços em vez de monolito
- **Contexto:** os dados do campus pertencem, no mundo real, a **setores e sistemas diferentes**. O trabalho exige conceitos de SD e o uso de várias EC2.
- **Decisão:** cada setor é um serviço autônomo (Biblioteca, Acadêmico), simulando o sistema próprio do setor; a IA fica num serviço separado; o Gateway integra todos.
- **Consequências:** (+) integração de sistemas heterogêneos, escalabilidade granular, isolamento de falhas. (−) mais complexidade de comunicação e deploy.

### ADR-002: Gateway orquestrador próprio em Python em vez de GraphQL Federation
- **Contexto:** a Federation exige um router não-Python e composição de schemas; o paralelismo, os timeouts e a falha parcial são o foco didático.
- **Decisão:** gateway próprio (FastAPI + Strawberry), cujos *resolvers* chamam os serviços.
- **Consequências:** (+) controle total e conceitos visíveis no código. (−) o schema público é mantido à mão. A Federation fica como trabalho futuro.

### ADR-003: Dados enviados no prompt em vez de RAG
- **Contexto:** os dados são estruturados e pequenos, e já são obtidos por consultas aos serviços.
- **Decisão:** o Gateway executa as consultas escolhidas e envia os resultados ao Assistente, que os inclui no prompt de redação. Sem banco vetorial nem *embeddings*.
- **Consequências:** (+) simples, previsível e sem infraestrutura extra. (−) não serve para documentos longos (regimento, editais). Evolução: um serviço de documentos com índice vetorial, consultado como mais um serviço.

### ADR-004: A IA interpreta a pergunta escolhendo consultas de um catálogo fechado
- **Contexto:** o usuário escreve em linguagem natural; o sistema precisa saber **onde** e **o que** pesquisar. Consultar todos os serviços em toda pergunta não escala e não usa a pergunta para dirigir a busca. Deixar a IA gerar queries livremente é arriscado.
- **Decisão:** uma primeira chamada à IA (`interpretar`) traduz a pergunta em consultas do catálogo (RNF01), em JSON. O Gateway valida a escolha e executa as consultas. Uma segunda chamada (`redigir`) escreve a resposta.
- **Consequências:** (+) busca dirigida pela pergunta; a IA nunca executa nada; o catálogo serve também ao modo cru. (−) duas chamadas à IA por pergunta, o que gasta a cota mais rápido (mitigado pelo cache de interpretações, ADR-009); a IA pode escolher mal (mitigado pelas fontes na resposta).

### ADR-005: Sem modo conversa
- **Contexto:** o objetivo é tirar dúvidas pontuais sobre o campus. Um modo conversa aumenta o prompt a cada mensagem (mais gasto de cota), abre espaço para uso fora do propósito e exige guardar histórico.
- **Decisão:** cada pergunta é independente. O modo conversa fica fora do escopo.
- **Consequências:** (+) Gateway e Assistente totalmente stateless; menor gasto com IA. (−) o usuário precisa repetir o contexto em perguntas de acompanhamento. Se for implementado no futuro: histórico no Redis por `conversaId` com TTL, sem login.

### ADR-006: PostgreSQL próprio por serviço (banco por serviço)
- **Contexto:** cada setor é dono dos seus dados, e nenhum outro serviço pode acessá-los diretamente. O SQLite foi considerado (sem container extra), mas é um arquivo local: só aceita um escritor por vez e não é acessível pela rede, o que impediria réplicas do serviço no futuro.
- **Decisão:** a Biblioteca e o Acadêmico têm, cada um, o **seu próprio PostgreSQL**, num container na mesma instância do serviço, com os dados num volume do Docker. O acesso é assíncrono (`asyncpg`). Os dados fictícios são carregados quando o banco está vazio.
- **Consequências:** (+) banco "de verdade", acessível pela rede e com suporte a replicação; o serviço poderia ganhar réplicas stateless apontando para o mesmo banco. (−) um container a mais em cada instância (~60 a 100 MB de RAM numa t3.micro) e credenciais para gerenciar no `.env`. Réplicas do **banco** continuam fora do escopo: exigiriam replicação primário-réplica e as escolhas do teorema CAP.

### ADR-007: Docker Compose por instância em vez de Swarm/K3s
- **Decisão:** um Compose por EC2; Swarm como trabalho futuro.
- **Consequências:** (+) simples e depurável. (−) sem recuperação automática quando uma instância inteira cai.

### ADR-008: Vários provedores de IA com fallback em cadeia
- **Contexto:** a API de IA é uma dependência externa sujeita a cota esgotada (HTTP 429), instabilidade e lentidão. Os planos gratuitos têm limites por minuto e por dia.
- **Decisão:** cadeia ordenada e configurável (`IA_PROVEDORES=groq,gemini`): **Groq → Gemini → modos de degradação do RF05**. A ordem começou como Gemini → Groq, mas em 13/12 o Gemini passou horas com timeouts e HTTP 503 (modelo sobrecarregado), enquanto o Groq respondeu certo a todas as perguntas da demo em ~1 s. Como a ordem é só configuração, foi invertida sem mudar código. Cada provedor fica atrás de uma interface comum (Adapter/Strategy), com timeout próprio (5 s) e **circuit breaker** por provedor (estado em memória, por réplica): uma falha de rede ou HTTP (ex.: 429, 503) abre o disjuntor por 60 s, e as chamadas seguintes vão direto para o próximo provedor. Uma resposta fora do formato JSON passa para o próximo provedor, sem abrir o disjuntor. Modelos: `gemini-3.5-flash` (o `flash-lite` errou cálculos de prazo nos testes) e `openai/gpt-oss-120b` no Groq.
- **Consequências:** (+) elimina o ponto único de falha da IA; `provedorIA` torna o fallback demonstrável. (−) mais código e chaves; estilos de resposta diferentes por provedor; cada réplica aprende sozinha o estado dos disjuntores.

### ADR-009: Disponibilidade com atraso limitado (cache com TTL + invalidação por eventos)
- **Contexto:** pelo teorema CAP, quando há cópias de um dado (aqui, o cache), é preciso escolher entre sempre responder (disponibilidade) e nunca responder com dado velho (consistência). Para informações do campus, um dado alguns minutos atrasado tem custo baixo (no pior caso, o aluno vai à biblioteca e o livro já saiu).
- **Decisão:** priorizar a disponibilidade, com atraso limitado: TTL de 5 min nos resultados, invalidação imediata por eventos (RF07) e indicação de `origem: "cache"` na resposta. As escritas vão sempre ao serviço dono do dado, que é a única cópia "oficial". A interpretação (pergunta → consultas) não depende dos dados e fica 24 h em cache, com a data de hoje na chave.
- **Consequências:** (+) menos chamadas aos serviços e à IA; o sistema responde mesmo se o RabbitMQ cair. (−) janela de até 5 min com dado desatualizado se um evento se perder. Evolução: padrão *outbox* para garantir a publicação dos eventos.

### ADR-010: Token por setor nas mutations, sem login de usuários
- **Contexto:** consultas são públicas, mas atualizações (RF06) não podem ficar abertas. Não há usuários cadastrados (seção 3.4).
- **Decisão:** cada serviço de setor exige `Authorization: Bearer <TOKEN_SETOR>` nas mutations e valida o token ele mesmo (o dono do dado decide). O Gateway apenas repassa o cabeçalho.
- **Consequências:** (+) simples e sem estado. (−) não identifica qual funcionário fez a operação. Evolução: login com JWT, que qualquer réplica valida sozinha.

### ADR-011: Balanceamento do Assistente no Gateway (lado do cliente)
- **Contexto:** há duas réplicas do Assistente; é preciso distribuir as chamadas e contornar uma réplica caída. O NGINX também poderia fazer isso.
- **Decisão:** o Gateway mantém a lista `ASSISTENTE_URLS`, alterna entre elas (round robin) e, se uma falhar, tenta a seguinte.
- **Consequências:** (+) balanceamento e nova tentativa visíveis no código Python, fáceis de demonstrar. (−) a lista de réplicas do Assistente é fixa na configuração. Os setores já se registram sozinhos (ADR-016); estender os anúncios ao Assistente é a evolução natural.

### ADR-012: HTTPS com terminação TLS no NGINX (DuckDNS + Let's Encrypt)
- **Contexto:** as mutations levam o token do setor no cabeçalho `Authorization`. Em HTTP, ele trafegaria em texto puro pela internet e poderia ser capturado e reutilizado. Um certificado válido exige um nome de domínio, e o IP público do Learner Lab muda quando o laboratório reinicia.
- **Decisão:** HTTPS só na borda: o NGINX recebe na porta 443, termina o TLS e repassa ao Gateway em HTTP, dentro da mesma instância. A borda é apontada por um domínio gratuito do DuckDNS, atualizado pela própria borda ao iniciar (sem Elastic IP, para economizar créditos), e o certificado é emitido pelo Let's Encrypt (certbot). A porta 80 só redireciona para HTTPS e atende a validação do certificado. Fallback: certificado autoassinado no mesmo caminho.
- **Consequências:** (+) token e perguntas criptografados no trecho público; nenhum serviço Python muda; sem aviso do navegador. (−) o tráfego dentro da VPC continua em HTTP (aceitável numa rede privada isolada por Security Groups; evolução: TLS mútuo entre os serviços); dependência de um serviço externo de DNS; o certificado precisa ser renovado a cada ~90 dias.

### ADR-013: Acesso SSH às instâncias internas pela borda (bastion host)
- **Contexto:** todas as instâncias precisam de SSH para o deploy, mas cada porta 22 aberta à internet é uma superfície de ataque.
- **Decisão:** só a borda aceita SSH do IP do desenvolvedor. As instâncias internas aceitam SSH apenas vindo do `sg-borda`, e o acesso é feito com `ProxyJump`, sem copiar a chave privada para a borda.
- **Consequências:** (+) uma única porta 22 exposta (menor superfície de ataque, defesa em profundidade). (−) se a borda cair, perde-se o SSH às internas; em emergência, libera-se temporariamente a porta 22 do `sg-interno` para o IP do desenvolvedor.

### ADR-014: Componentes de entrada e de infraestrutura juntos na instância de borda
- **Contexto:** NGINX, Gateway, Redis e RabbitMQ poderiam ficar em instâncias separadas, mas o Learner Lab limita o número de instâncias e os créditos.
- **Decisão:** os quatro rodam na borda, **cada um no seu container**. Eles se comunicam só pela rede, com endereços vindos de variáveis de ambiente (`REDIS_URL`, `RABBITMQ_URL`): estão **juntos na mesma máquina, mas não acoplados**.
- **Consequências:** (+) menos instâncias; mover Redis e RabbitMQ para outra instância é só trocar o `.env`. (−) **destino compartilhado**: se a borda cair, os quatro caem juntos. A falha do Redis ou do RabbitMQ apenas degrada o sistema (sem cache; cache expira pelo TTL; sem anúncios, o Gateway segue com os últimos endereços conhecidos e só deixa de descobrir serviços novos), mas a entrada (NGINX + Gateway) é um **ponto único de falha**. Evolução: duas ou mais instâncias de borda com NGINX + Gateway, atrás de um Load Balancer da AWS, o que é possível porque o Gateway é stateless (RNF06); Redis e RabbitMQ passam então para uma instância própria, compartilhada pelas bordas.

### ADR-015: O Gateway orquestra, e não a IA
- **Contexto:** uma alternativa seria a IA como agente orquestrador: ela receberia a pergunta e decidiria, chamada a chamada, quais serviços consultar (*tool calling* iterativo), executando as consultas ela mesma.
- **Decisão:** a orquestração fica no **Gateway**, em código determinístico. A IA participa em dois pontos bem delimitados (interpretar e redigir), e o Gateway valida a interpretação antes de executar qualquer coisa.
- **Consequências:** (+) paralelismo, timeouts, resposta parcial, cache e fallback ficam sob controle do código, previsíveis e testáveis; no máximo duas chamadas à IA por pergunta (custo e cota previsíveis); `consultasExecutadas` e `servicosIndisponiveis` são fatos registrados pelo Gateway, não relatos da IA; a IA nunca executa nada (RNF01); o sistema funciona sem IA (modo cru). (−) perguntas que exigem várias etapas dependentes ("ache o livro e, pelo assunto, sugira outros") não são atendidas numa única pergunta. Evolução: nível 3 de autonomia (seção 5.5), com o agente usando o mesmo catálogo e as mesmas validações do Gateway.


### ADR-016: Descoberta de serviços por anúncios no RabbitMQ
- **Contexto:** o catálogo e os endereços dos setores ficavam no Gateway (`catalogo.py` e `BIBLIOTECA_URL`/`ACADEMICO_URL`). Um setor novo exigia mudar o código do Gateway, e quem melhor conhece as consultas de um setor é o próprio setor.
- **Decisão:** cada setor declara o seu catálogo e, a cada 10 s, publica no RabbitMQ um **anúncio** (`<setor>.anuncio`) com o seu endereço (`URL_ANUNCIADA`), a instância e o catálogo: um *heartbeat*. O Gateway consome os anúncios na mesma fila dos eventos e monta o **registro de serviços** (`gateway/registro.py`). Regras: (1) só entram consultas de leitura (`query`, sem `mutation`/`subscription`); (2) um `id` pertence ao primeiro setor que o anunciou; (3) mensagens malformadas são ignoradas; (4) o catálogo aprendido **não expira**, para a resposta parcial continuar avisando de um setor fora (RF04); (5) endereços sem anúncio há 30 s saem do *round robin*, mas, se nenhum estiver recente (ex.: RabbitMQ fora), o Gateway usa o último conhecido e a própria chamada decide se o setor está no ar. As escritas (mutations) continuam declaradas no Gateway.
- **Consequências:** (+) um setor novo entra sem mudar o Gateway: sobe, anuncia e passa a ser usado pela IA, pelo modo cru e pelo painel de estado; réplicas de um setor com endereços diferentes entram no *round robin* sozinhas; usa o RabbitMQ que já existia. (−) logo após reiniciar, o Gateway fica até 10 s com o catálogo vazio, até o primeiro anúncio; um setor desligado de propósito continua no catálogo até o Gateway reiniciar; quem consegue publicar no RabbitMQ consegue registrar um serviço (mitigado: senha e porta 5672 aberta só às instâncias internas). Alternativas: GraphQL Federation (mais complexa, e a IA ainda precisaria de um catálogo) e catálogo gerado por introspecção (exporia tudo o que o serviço tem).

---

## 10. Requisitos de qualidade

### Cenários de qualidade (testáveis na demo)

| ID | Qualidade | Cenário | Resposta esperada |
|---|---|---|---|
| Q1 | Disponibilidade | A instância da Biblioteca é parada durante o uso | O sistema responde com os dados do Acadêmico e informa que a Biblioteca está indisponível (RF04, RNF04) |
| Q2 | Disponibilidade | Uma réplica do Assistente é parada | As perguntas continuam sendo respondidas pela outra réplica |
| Q3 | Disponibilidade | Nenhum provedor de IA responde na interpretação | `modo: ESCOLHA_MANUAL`, com o catálogo para o usuário escolher (RF05) |
| Q4 | Disponibilidade | A IA falha só na redação | `modo: DADOS_CRUS`, com os dados das consultas (RF05) |
| Q5 | Escalabilidade | Várias perguntas seguidas | As chamadas alternam entre as réplicas (`respondidoPor`) |
| Q6 | Consistência | Um empréstimo é registrado e o livro é consultado logo depois | A consulta já mostra a nova quantidade disponível (cache invalidado pelo evento) |
| Q7 | Desempenho | A mesma pergunta é feita duas vezes | A segunda resposta usa o cache (`origem: "cache"`) e não chama a IA para interpretar |
| Q8 | Recuperação | A instância parada é religada | O serviço volta a responder sem intervenção manual nos containers |
| Q9 | Transparência | O cliente faz uma consulta | O cliente usa um único endpoint, sem conhecer os serviços internos |

---

## 11. Riscos e débitos técnicos

| Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|
| Escopo completo em pouco tempo | Alta | Alto | Ordem de implementação em que sempre existe uma versão funcionando: parte síncrona primeiro, depois cache, eventos e mutations (seção 4) |
| Problemas de rede ou Security Groups na AWS | Alta | Alto | Deploy de teste cedo. Feito em 13/12: as 5 instâncias se comunicam pelos IPs privados e o acesso direto às internas é bloqueado |
| Chaves e limites das APIs de IA | Média | Alto | Obter as chaves primeiro; cache de interpretações; modos do RF05 |
| Memória da t3.micro na borda (nginx, gateway, redis, rabbitmq) | Média | Médio | Limitar a memória do RabbitMQ; se faltar, mover redis e rabbitmq para uma EC2-6 |
| Sessão do Learner Lab expirar na apresentação | Média | Alto | Iniciar a sessão com antecedência; `restart: unless-stopped` |
| IA escolher a consulta errada ou devolver JSON inválido | Média | Médio | Validação no Gateway; `ESCOLHA_MANUAL`; fontes na resposta |
| IA inventar informações (alucinação) | Média | Médio | Prompt restrito aos dados; mostrar as fontes |
| Queda da instância de borda (ponto único de falha) | Baixa | Alto | `restart: unless-stopped`; evolução com várias bordas atrás de um Load Balancer (ADR-014) |
| Falha na emissão do certificado (DNS não propagado, limite do Let's Encrypt) | Média | Médio | Testar o DNS antes; fallback para certificado autoassinado no mesmo caminho (ADR-012) |
| Esgotar a cota de IA com perguntas enormes ou em massa | Média | Médio | Pergunta limitada a 300 caracteres (Gateway e página); cache; disjuntor; segundo provedor; modo sem IA. Limite por IP descartado: no campus todos saem pelo mesmo IP (NAT). Evolução: limite global de chamadas à IA no Gateway (*token bucket*) |
| Usuário digitar dados pessoais, enviados a provedores de IA externos | Baixa | Médio | Aviso na página ("não digite dados pessoais"); só a pergunta e dados públicos do campus vão à IA |

**Débitos técnicos assumidos:** sem login de usuários (token por setor); sem modo conversa; serviços com estado sem réplicas; testes automatizados limitados; circuit breaker sem estado compartilhado entre réplicas; eventos podem se perder se o RabbitMQ cair (sem *outbox*); registro de serviços só em memória (até 10 s de catálogo vazio após reiniciar o Gateway; evolução: guardar o registro no Redis); anúncios aceitos de quem tem a senha do RabbitMQ (evolução: assinar os anúncios); entrada (NGINX + Gateway) sem redundância (ADR-014); tráfego interno da VPC sem TLS (ADR-012); token de setor fixo, sem expiração nem identificação de quem fez a escrita (evolução: login por funcionário com JWT); containers rodando como root (evolução: usuário sem privilégio no Dockerfile); GraphiQL e introspecção públicos (aceitável: as consultas já são públicas e as escritas exigem token).

---

## 12. Glossário

| Termo | Definição |
|---|---|
| **API Gateway** | Ponto único de entrada que roteia, protege e orquestra as chamadas aos serviços |
| **Catálogo de consultas** | Lista fechada das consultas que a IA (e o usuário, no modo cru) pode escolher |
| **Modo cru** | Uso do sistema sem IA: o usuário escolhe a consulta e recebe os dados |
| **Resolver** | Função que obtém os dados de um campo GraphQL |
| **Subgraph / Supergraph** | Na Federation: o schema de um serviço / o schema composto de todos |
| **Stateless** | Componente que não guarda estado entre requisições e, por isso, pode ser replicado livremente |
| **Cache / TTL** | Cópia temporária de um resultado para evitar buscá-lo de novo / tempo de vida dessa cópia |
| **Pub/Sub** | Comunicação em que produtores publicam eventos sem saber quem vai consumi-los |
| **Teorema CAP** | Em caso de partição de rede, um sistema com dados replicados precisa escolher entre consistência e disponibilidade |
| **Circuit breaker** | Mecanismo que para de chamar um serviço que está falhando, por um tempo, para não desperdiçar recursos |
| **LLM** | *Large Language Model*, o modelo de IA que gera texto |
| **Saída estruturada** | Resposta do LLM num formato definido (aqui, JSON), que o programa consegue validar |
| **Tool calling** | Capacidade de o LLM pedir a execução de funções definidas pelo desenvolvedor |
| **RAG** | *Retrieval-Augmented Generation*: buscar documentos relevantes e incluí-los no prompt |
| **Security Group** | Firewall virtual da AWS associado a instâncias |
| **HTTPS / TLS** | HTTP criptografado; o TLS é o protocolo que faz a criptografia e garante, pelo certificado, a identidade do servidor |
| **Terminação TLS** | O proxy de entrada decifra o HTTPS e repassa as requisições em HTTP pela rede interna |
| **Bastion host** | Única máquina acessível por SSH da internet, usada como passagem para as demais |
| **Ponto único de falha (SPOF)** | Componente cuja falha derruba o sistema inteiro |
| **ADR** | *Architecture Decision Record*: registro curto de uma decisão de arquitetura |

---

## 13. Conceitos de Sistemas Distribuídos aplicados

> Base para a seção "Finalidade" do README. Marcar ✅ **apenas** quando estiver implementado de fato.

| Conceito (aula) | Onde aparece | Implementado? |
|---|---|---|
| Arquitetura cliente-servidor (SD 02) | Cliente ↔ NGINX ↔ Gateway ↔ Serviços | ✅ |
| Microsserviços e API Gateway (SD 02) | Seções 4 e 5 | ✅ |
| Transparência de acesso, localização, replicação e falha (SD 01) | Um único schema público; réplicas e falhas ocultas do cliente | ✅ |
| Escalabilidade horizontal e balanceamento de carga (SD 01) | Réplicas do Assistente em EC2 diferentes, round robin no Gateway | ✅ |
| Descoberta de serviços e *heartbeat* | Setores se anunciam no RabbitMQ a cada 10 s; o Gateway monta o registro (ADR-016) | ✅ |
| Componentes stateless (SD 01) | Gateway e Assistente | ✅ |
| Concorrência com asyncio, I/O-bound (SD 03) | `async`/`await` em todos os serviços; `asyncio.gather` | ✅ |
| Sincronização com semáforo (SD 05) | `asyncio.Semaphore` no Assistente | ✅ |
| Comunicação entre processos e sockets TCP (SD 06/08) | GraphQL/HTTP e AMQP sobre TCP entre máquinas | ✅ |
| Tolerância a falhas | Timeouts, resposta parcial, fallback de IA, circuit breaker, nova tentativa | ✅ |
| EDA, Pub/Sub e Produtor-Consumidor (SD 02/05) | Serviços publicam no RabbitMQ; Gateway consome | ✅ |
| Cache e consistência (apresentação Redis) | Redis com TTL e invalidação por eventos; ADR-009 (CAP) | ✅ |
| Deploy distribuído (apresentação Deploy Moderno) | 5 EC2 + Docker Compose | ✅ |
