<p align="center"><img src="nginx/html/logo.png" width="96" alt="Logo do Nexo Campus"></p>

# Nexo Campus

**Um ponto único de consulta, em linguagem natural, aos sistemas independentes dos setores de um campus.**

> Pergunte "*O livro de Sistemas Distribuídos do Tanenbaum está disponível e até quando posso ficar com ele?*" e o Nexo Campus consulta a Biblioteca, faz o cálculo com as regras de empréstimo e responde, citando de onde veio cada dado.

 **Documentação técnica completa:** [`documentation.md`](documentation.md) (arc42 + C4, 15 decisões de arquitetura registradas)

---

## Sumário

1. [Apresentação do projeto](#1-apresentação-do-projeto)
2. [Finalidade](#2-finalidade)
3. [Principais funcionalidades](#3-principais-funcionalidades)
4. [Arquitetura](#4-arquitetura)
5. [Tecnologias utilizadas](#5-tecnologias-utilizadas)
6. [Instruções para deploy](#6-instruções-para-deploy)
7. [Como usar e demonstrar](#7-como-usar-e-demonstrar)
8. [Licença](#licença)

---

## 1. Apresentação do projeto

### Visão geral

Num campus, cada setor (biblioteca, secretaria acadêmica etc.) mantém **seu próprio sistema**, com seus próprios dados. Para saber se um livro está disponível **e** quando termina o semestre, o aluno precisa consultar lugares diferentes, cada um com sua interface.

O **Nexo Campus** integra esses sistemas autônomos num **único ponto de acesso GraphQL** e permite fazer perguntas em **linguagem natural**:

1. um modelo de IA **interpreta** a pergunta, escolhendo consultas numa **lista fechada** (o catálogo);
2. o Gateway **valida** a escolha e executa as consultas **em paralelo** nos serviços dos setores;
3. a IA **redige** a resposta usando somente os dados obtidos, e a resposta informa as fontes.

### Objetivos

- Integrar sistemas independentes, cada um dono dos seus dados, sem acoplar um ao outro.
- Continuar respondendo quando partes do sistema falham: um setor fora do ar, uma réplica caída, a IA indisponível.
- Usar IA com **segurança e previsibilidade**: a IA nunca acessa os dados diretamente nem escreve consultas.
- Exercitar, num sistema real em 5 máquinas na nuvem, os conceitos da disciplina.

### Justificativa: por que não um chatbot tradicional?

| Abordagem | Problema |
|---|---|
| Chatbot de FAQ | Respostas prontas; os dados ficam congelados (ninguém atualiza um FAQ a cada empréstimo) |
| Chatbot de intenções com APIs (Rasa, Dialogflow) | Cada intenção precisa de frases de treino; perguntas que juntam dois assuntos ou calculam datas exigem regras escritas à mão |
| Chatbot com IA e documentos (RAG) | Dados como "exemplares disponíveis" mudam a todo momento; documentos ficam desatualizados |
| IA como orquestradora (chama as APIs sozinha) | Comportamento imprevisível, risco de *prompt injection*, mais chamadas de IA e mais custo |
| **Nexo Campus** | A IA só **interpreta** e **redige**; quem acessa os dados é o Gateway, com um catálogo fechado e validado. Se a IA cair, o sistema continua útil sem ela |

**Em uma frase:** o Nexo Campus mantém a estrutura previsível de um chatbot tradicional (catálogo fechado e validado) e usa a IA só onde regras escritas à mão são fracas: **entender texto livre** e **redigir respostas que juntam e calculam dados**. Se a IA falhar, sobra o chatbot tradicional: o menu de consultas.

Detalhes, incluindo as limitações assumidas: seção 1.4 e ADR-015 da [documentação](documentation.md).

---

## 2. Finalidade

Projeto desenvolvido como **Trabalho Final da disciplina de Sistemas Distribuídos** do curso de Bacharelado em Sistemas de Informação (6º período) do **IFNMG – Campus Januária**.

- **Repositório oficial da disciplina:** [adrianoifnmg/SistemasDistribuidos](https://github.com/adrianoifnmg/SistemasDistribuidos)
- **Professor orientador:** Prof. MSc. Adriano Antunes Prates ([@adrianoifnmg](https://github.com/adrianoifnmg))
- **Autor:** Victor Silva

> Projeto acadêmico, **não oficial**: não é um sistema do IFNMG. Os dados (livros, calendário, setores) são **fictícios**.

### Conceitos de Sistemas Distribuídos aplicados

| Conceito | Onde aparece no projeto |
|---|---|
| **Arquitetura cliente-servidor** | Navegador ↔ NGINX ↔ Gateway ↔ serviços |
| **Microsserviços e API Gateway** | 4 serviços independentes; o Gateway é o único ponto de entrada e orquestra as chamadas |
| **Comunicação entre processos** | GraphQL sobre HTTP (síncrono) e AMQP pelo RabbitMQ (assíncrono), entre máquinas diferentes, sobre TCP |
| **Troca de mensagens, EDA, Pub/Sub** | Os setores publicam eventos de alteração; cada Gateway consome numa fila própria e invalida o seu cache |
| **Concorrência e paralelismo (asyncio)** | `async`/`await` em todos os serviços; consultas aos setores executadas em paralelo com `asyncio.gather` |
| **Sincronização** | `asyncio.Semaphore` limita chamadas simultâneas à IA; `UPDATE` atômico impede que dois empréstimos peguem o último exemplar |
| **Escalabilidade horizontal e balanceamento de carga** | 2 réplicas do Assistente em máquinas diferentes, com *round robin* no Gateway |
| **Descoberta de serviços** | Cada setor se anuncia no RabbitMQ a cada 10 s (*heartbeat*) com o seu endereço e o seu catálogo; o Gateway monta o registro sozinho, sem endereços fixos dos setores |
| **Componentes stateless** | Gateway e Assistente não guardam estado entre requisições e podem ser replicados |
| **Tolerância a falhas** | Timeouts em toda chamada remota, resposta parcial, nova tentativa na outra réplica, *fallback* entre provedores de IA, *circuit breaker*, modos degradados |
| **Transparência** (acesso, localização, replicação, falha) | O cliente vê um único schema; não sabe quantas réplicas existem nem quais falharam |
| **Cache e consistência (CAP)** | Redis com TTL e invalidação por eventos: escolhemos disponibilidade com atraso limitado (ADR-009) |
| **Banco por serviço** | Cada setor tem o seu PostgreSQL; nenhum serviço lê o banco do outro |
| **Segurança** | HTTPS (Let's Encrypt), apenas a borda é pública, SSH pelo *bastion*, token por setor nas escritas |
| **Deploy distribuído** | 5 instâncias EC2 na AWS, cada uma com Docker Compose |

---

## 3. Principais funcionalidades

- **Perguntas em linguagem natural** sobre biblioteca e calendário acadêmico, com resposta redigida pela IA (RF01).
- **Fontes na resposta:** quais consultas foram feitas, em quais serviços, se o dado veio do cache, qual IA e qual réplica responderam (RF02, RNF02).
- **Modo sem IA:** o usuário escolhe as consultas do catálogo e vê os dados crus (RF03).
- **Resposta parcial:** com um setor fora do ar, responde com o que tiver e avisa o que faltou (RF04).
- **Modos degradados:** sem IA para interpretar, oferece o catálogo; sem IA para redigir, devolve os dados (RF05).
- **Escrita pelos setores** com token: empréstimo e devolução de livros, alteração de eventos (RF06).
- **Cache invalidado por eventos:** uma alteração apaga o cache em ~50 ms (RF07).
- **Descoberta de serviços:** cada setor publica o próprio catálogo e se anuncia; um setor novo entra sem mudar o Gateway.

**Consultas do catálogo:** `buscarLivros(termo?)`, `infoBiblioteca`, `calendario(termo?, desde?, ate?)`, `setores(termo?)`.

---

## 4. Arquitetura

**Modelo adotado:** microsserviços com **API Gateway orquestrador**, comunicação síncrona (GraphQL/HTTP) para consultas e **assíncrona orientada a eventos** (RabbitMQ) para propagar alterações.

```mermaid
flowchart TB
    user["Aluno / Visitante"]
    func["Setor (com o seu token)"]

    subgraph borda["EC2 borda (única pública)"]
        nginx["NGINX<br/>HTTPS + página web"]
        gw["Gateway<br/>catálogo, orquestração,<br/>paralelismo, cache"]
        redis[("Redis")]
        mq[["RabbitMQ"]]
    end

    subgraph internas["EC2 internas (rede privada)"]
        bib["Biblioteca"] --- dbb[("PostgreSQL")]
        aca["Acadêmico"] --- dba[("PostgreSQL")]
        as1["Assistente #1"]
        as2["Assistente #2"]
    end

    ia["APIs de IA<br/>Groq → Gemini"]

    user -->|HTTPS| nginx
    func -->|HTTPS + token| nginx
    nginx --> gw
    gw -->|GraphQL| bib
    gw -->|GraphQL| aca
    gw -->|"GraphQL (round robin)"| as1
    gw -->|"GraphQL (round robin)"| as2
    gw <--> redis
    bib -->|"eventos e anúncios"| mq
    aca -->|"eventos e anúncios"| mq
    mq -->|evento| gw
    as1 --> ia
    as2 --> ia
```

**Sobre os setores:** num campus real, Biblioteca e Acadêmico seriam os sistemas que cada setor já usa, independentes do Nexo Campus. Sem acesso a eles, foram construídos neste trabalho com dados fictícios. O que é simulado é o dono desses sistemas, não a distribuição: cada um roda como serviço próprio, em máquina própria, com o seu banco. As escritas (RF06) representam o sistema do setor avisando uma alteração; quem escreve é identificado pelo token do setor, não por um login de pessoa.

**Fluxo de uma pergunta:** Gateway → Assistente (*interpretar*: qual consulta fazer?) → Gateway valida no catálogo → Biblioteca e Acadêmico **em paralelo** (ou cache) → Assistente (*redigir*) → resposta com as fontes.

### Por que esta arquitetura

| Decisão | Justificativa |
|---|---|
| **Microsserviços**, um por setor | Representa a realidade: cada setor tem seu sistema e seus dados; um setor fora do ar não derruba os outros |
| **Gateway orquestrador próprio** | Um ponto de entrada com catálogo fechado, validação, timeouts e resposta parcial; a IA não tem acesso direto aos dados (ADR-002, ADR-015) |
| **IA só interpreta e redige** | Previsível, segura contra *prompt injection* e com funcionamento degradado sem a IA (ADR-004) |
| **Assistente separado e replicado** | A chamada à IA é a parte mais lenta e instável: isolada, pode ser escalada e falhar sem afetar o Gateway (ADR-011) |
| **Eventos + cache** | Consultas repetidas não sobrecarregam os setores, e as alterações aparecem quase imediatamente (ADR-009) |
| **Só a borda é pública** | Menor superfície de ataque; serviços internos acessíveis apenas pela rede privada (ADR-013, ADR-014) |

Diagramas C4, fluxos de mensagens de cada cenário de falha, modelo de dados e as 15 ADRs: [`documentation.md`](documentation.md).

---

## 5. Tecnologias utilizadas

| Tecnologia | Uso | Por que |
|---|---|---|
| **Python 3.14** + **asyncio** | Todos os serviços | Linguagem da disciplina; `asyncio` é ideal para um sistema que passa a maior parte do tempo esperando a rede (I/O-bound) |
| **FastAPI** + **Uvicorn** | Servidor HTTP assíncrono | Leve, moderno, nativamente assíncrono |
| **GraphQL** (Strawberry) | API de todos os serviços | Schema tipado e autodocumentado; o cliente pede só os campos que quer; um único endpoint público |
| **httpx** | Chamadas entre serviços | Cliente HTTP assíncrono com timeouts separados de conexão e de resposta |
| **PostgreSQL 18** + **asyncpg** | Banco de cada setor | Banco relacional robusto, com transações e `CHECK`; driver assíncrono e consultas parametrizadas |
| **Redis** | Cache no Gateway | Em memória, rápido, com expiração (TTL) nativa |
| **RabbitMQ** (aio-pika) | Eventos de alteração | *Broker* de mensagens padrão de mercado, com *exchange topic* para Pub/Sub |
| **Groq** (`gpt-oss-120b`) e **Google Gemini** (`gemini-3.5-flash`) | Interpretar e redigir | Dois provedores independentes com nível gratuito: se um falhar, o outro assume |
| **NGINX** | *Reverse proxy*, HTTPS, página web | Terminação TLS num único ponto, desempenho, padrão de mercado |
| **Docker** + **Docker Compose** | Empacotamento e execução | Mesmo ambiente local e na nuvem; um `compose` por tipo de instância |
| **uv** | Dependências Python | Rápido, com *lockfile* (builds reproduzíveis) |
| **AWS EC2** (Debian 13) | Infraestrutura | 5 máquinas reais em rede privada, com *security groups* |
| **DuckDNS** + **Let's Encrypt** | Domínio e certificado | HTTPS válido e gratuito, mesmo sem IP fixo |

**Padrões aplicados:** API Gateway, Pub/Sub, *Adapter/Strategy* (provedores de IA), *Circuit Breaker*, *Retry*, *Timeout*, *Special Case* (cache e publicador ausentes), *Bulkhead* (semáforo), banco por serviço, *bastion host*.

---

## 6. Instruções para deploy

### 6.1 Rodar localmente (uma máquina)

**Pré-requisitos:** Docker com Compose, `openssl`, e uma chave de API gratuita da [Groq](https://console.groq.com/keys) e/ou do [Google AI Studio](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/VictorVinicius2004/nexo-campus.git
cd nexo-campus

cp .env.example .env              # preencha GROQ_API_KEY e/ou GEMINI_API_KEY
sh nginx/gerar-cert-local.sh      # certificado autoassinado para o HTTPS local

docker compose up -d --build
```

Acesse **https://localhost:8443** (aceite o aviso do certificado autoassinado). O GraphiQL fica em https://localhost:8443/graphql e o estado dos serviços em https://localhost:8443/api/status.

Tokens das escritas no ambiente local: `token-biblioteca-local` e `token-secretaria-local`.

### 6.2 Deploy distribuído na AWS (5 instâncias)

| Instância | Containers | *Security group* |
|---|---|---|
| `nexo-borda` | NGINX, Gateway, Redis, RabbitMQ | `sg-borda`: 80 e 443 públicas; 22 do IP do administrador; 5672 do `sg-interno` |
| `nexo-biblioteca` | Biblioteca + PostgreSQL | `sg-interno`: 8000 e 22 só a partir do `sg-borda` |
| `nexo-academico` | Acadêmico + PostgreSQL | `sg-interno` |
| `nexo-assistente1` e `2` | Assistente | `sg-interno` |

**1. Criar as instâncias:** 5 × EC2 `t3.micro` com Debian 13, os dois *security groups* acima e a mesma chave SSH.

**2. Acesso SSH:** só a borda é acessível de fora; as internas são acessadas por ela (*bastion*). Em `~/.ssh/config`:
```
Host nexo-borda
    HostName SEU_DOMINIO.duckdns.org
    User admin
    IdentityFile ~/.ssh/SUA_CHAVE.pem

Host nexo-biblioteca
    HostName IP_PRIVADO_DA_BIBLIOTECA
    User admin
    IdentityFile ~/.ssh/SUA_CHAVE.pem
    ProxyJump nexo-borda
# (repetir para academico, assistente1, assistente2)
```

**3. Em todas as instâncias**, instalar Docker e clonar o projeto:
```bash
sudo apt update && sudo apt install -y git ca-certificates curl
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker admin     # sair e entrar de novo
git clone https://github.com/VictorVinicius2004/nexo-campus.git
```

**4. Instâncias internas** (biblioteca, acadêmico, assistentes):
```bash
cd nexo-campus/deploy/servico
cp .env.example .env    # SERVICO, INSTANCIA_ID e as variáveis do serviço; senhas e tokens aleatórios (openssl rand -hex 16)
chmod 600 .env
docker compose up -d --build
```
`SERVICO=biblioteca|academico|assistente` escolhe o que sobe; `COMPOSE_PROFILES=banco` sobe também o PostgreSQL (só biblioteca e acadêmico). Os assistentes recebem as chaves de IA; biblioteca e acadêmico recebem `TOKEN_SETOR`, o `RABBITMQ_URL` apontando para o IP privado da borda e `URL_ANUNCIADA` com o próprio IP privado (vai no anúncio: é por ele que o Gateway descobre o setor).

**5. Domínio (borda):** crie um subdomínio no [DuckDNS](https://www.duckdns.org) apontando para o IP público da borda. Como o IP muda quando a instância reinicia, a borda o atualiza sozinha com um *timer* do systemd que chama `https://www.duckdns.org/update?domains=SEU_DOMINIO&token=SEU_TOKEN` a cada 30 min e no boot.

**6. Certificado (borda):**
```bash
cd nexo-campus/deploy/borda
cp .env.example .env    # IPs privados dos assistentes e senha do RabbitMQ (os setores são descobertos pelos anúncios)
sh ../../nginx/gerar-cert-local.sh ../../nginx/certs   # certificado provisório
docker compose up -d --build                          # NGINX passa a servir o desafio do Let's Encrypt
sudo apt install -y certbot
sudo certbot certonly --webroot -w /var/www/certbot -d SEU_DOMINIO.duckdns.org
```
Depois, no `.env`, troque para `CERT_DIR=/etc/letsencrypt/live/SEU_DOMINIO.duckdns.org` e rode `docker compose up -d` de novo. A renovação é automática (`certbot.timer`). Para o NGINX recarregar o certificado novo, configure um *deploy hook* com `docker exec borda-nginx-1 nginx -s reload`.

**7. Conferir:** `https://SEU_DOMINIO.duckdns.org/api/status` deve mostrar todos os serviços `ok`.

**Atualizar uma instância:** `git pull && docker compose up -d --build` na pasta de deploy dela.

---

## 7. Como usar e demonstrar

**Perguntas de exemplo:**
- *O livro de Sistemas Distribuídos do Tanenbaum está disponível? Até quando posso ficar com ele se pegar hoje?*
- *Quando terminam as aulas e quando começam as férias?*
- *A biblioteca abre no sábado? Qual a multa por atraso?*
- *Com quem eu falo sobre estágio?*

**Escrita (GraphiQL em `/graphql`, aba *Headers*: `{"Authorization": "Bearer <token do setor>"}`):**
```graphql
mutation { registrarEmprestimo(livroId: "1") }
mutation { registrarDevolucao(livroId: "1") }
mutation { atualizarEvento(id: "14", entrada: {dataFim: "2026-12-19"}) }
```

**Cenários de falha para demonstrar:**

| Ação | O que acontece |
|---|---|
| Parar a Biblioteca (`docker compose stop servico`) | Resposta parcial: o Acadêmico responde e a resposta avisa o que faltou |
| Parar uma réplica do Assistente | O Gateway tenta a outra réplica; o usuário não percebe |
| Provedor de IA principal fora do ar | O outro provedor assume; a resposta mostra qual respondeu |
| Os dois Assistentes fora do ar | O sistema oferece o catálogo para o usuário escolher as consultas |
| Registrar um empréstimo | A próxima consulta vem do serviço, já atualizada (cache invalidado por evento) |
| Parar o RabbitMQ | As escritas continuam funcionando; o cache expira pelo TTL |
| Parar o Redis | Tudo funciona, só mais lento (sem cache) |

---

## Licença

O código está sob a [licença MIT](LICENSE): pode ser usado, modificado e redistribuído, desde que se mantenha o aviso de autoria.

A **logo** (`nginx/html/logo.png` e `favicon.png`) foi criada por terceiro para este projeto e é usada com permissão; ela **não** está coberta pela licença MIT.
