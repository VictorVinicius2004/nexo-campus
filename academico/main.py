# Serviço Acadêmico: calendário acadêmico e setores do campus, com API GraphQL.

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import date

import asyncpg
import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

from autorizacao import exigir_token_do_setor
from catalogo import CATALOGO
from eventos import anunciar_periodicamente, criar_publicador

SERVICO = "academico"
INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")
URL_ANUNCIADA = os.getenv("URL_ANUNCIADA")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://nexo:nexo@localhost:5432/academico")

ATUALIZAR_EVENTO = """
    UPDATE eventos
    SET titulo = COALESCE($2, titulo), data_inicio = COALESCE($3, data_inicio), data_fim = COALESCE($4, data_fim)
    WHERE id = $1
    RETURNING *
"""

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
publicador = criar_publicador(os.getenv("RABBITMQ_URL"), SERVICO)

banco: asyncpg.Pool | None = None


@strawberry.type
class EventoAcademico:
    id: strawberry.ID
    titulo: str
    tipo: str
    data_inicio: str
    data_fim: str


@strawberry.input
class EventoEntrada:
    titulo: str | None = None
    data_inicio: str | None = None
    data_fim: str | None = None


@strawberry.type
class Setor:
    id: strawberry.ID
    nome: str
    local: str
    horario_atendimento: str
    contato: str
    descricao: str


def filtro_por_palavras(termo: str | None, colunas: str) -> tuple[list[str], list]:
    palavras = [p for p in (termo or "").split() if len(p) >= 3]
    condicoes = [f"unaccent(lower({colunas})) LIKE unaccent(lower(${i}))" for i in range(1, len(palavras) + 1)]
    return condicoes, [f"%{p}%" for p in palavras]


def para_evento(linha: asyncpg.Record) -> EventoAcademico:
    return EventoAcademico(
        id=linha["id"],
        titulo=linha["titulo"],
        tipo=linha["tipo"],
        data_inicio=linha["data_inicio"].isoformat(),
        data_fim=linha["data_fim"].isoformat(),
    )


def ler_data(valor: str | None, nome: str) -> date | None:
    if valor is None:
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError:
        raise ValueError(f"'{nome}' deve estar no formato AAAA-MM-DD")


@strawberry.type
class Query:
    @strawberry.field(description="Eventos do calendário; desde/ate (AAAA-MM-DD) filtram os que acontecem no período")
    async def calendario(
        self, termo: str | None = None, desde: str | None = None, ate: str | None = None
    ) -> list[EventoAcademico]:
        condicoes, params = filtro_por_palavras(termo, "titulo || ' ' || tipo")
        if (data_desde := ler_data(desde, "desde")) is not None:
            params.append(data_desde)
            condicoes.append(f"data_fim >= ${len(params)}")
        if (data_ate := ler_data(ate, "ate")) is not None:
            params.append(data_ate)
            condicoes.append(f"data_inicio <= ${len(params)}")
        where = " AND ".join(condicoes) or "TRUE"
        linhas = await banco.fetch(f"SELECT * FROM eventos WHERE {where} ORDER BY data_inicio", *params)
        return [para_evento(linha) for linha in linhas]

    @strawberry.field(description="Setores do campus: local, horário de atendimento e contato")
    async def setores(self, termo: str | None = None) -> list[Setor]:
        condicoes, params = filtro_por_palavras(termo, "nome || ' ' || descricao")
        where = " AND ".join(condicoes) or "TRUE"
        linhas = await banco.fetch(f"SELECT * FROM setores WHERE {where} ORDER BY nome", *params)
        return [Setor(**dict(linha)) for linha in linhas]


@strawberry.type
class Mutation:
    @strawberry.mutation(description="RF06: altera título e/ou datas de um evento (exige o token da secretaria)")
    async def atualizar_evento(self, info: strawberry.Info, id: strawberry.ID, entrada: EventoEntrada) -> EventoAcademico:
        exigir_token_do_setor(info)
        valores = (entrada.titulo, ler_data(entrada.data_inicio, "dataInicio"), ler_data(entrada.data_fim, "dataFim"))
        try:
            linha = await banco.fetchrow(ATUALIZAR_EVENTO, int(id), *valores)
        except asyncpg.CheckViolationError:
            raise ValueError("a data de fim não pode ser anterior à data de início")
        if linha is None:
            raise ValueError(f"evento {id} não encontrado")
        await publicador.publicar("evento.atualizado", {"eventoId": linha["id"]})
        return para_evento(linha)


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    global banco
    banco = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=5)
    anuncio = {"url": URL_ANUNCIADA, "instancia": INSTANCIA_ID, "catalogo": CATALOGO}
    anunciante = asyncio.create_task(anunciar_periodicamente(publicador, anuncio)) if URL_ANUNCIADA else None
    yield
    if anunciante is not None:
        anunciante.cancel()
    await banco.close()


app = FastAPI(title=f"Nexo Campus: {SERVICO}", lifespan=ciclo_de_vida)
app.include_router(GraphQLRouter(strawberry.Schema(query=Query, mutation=Mutation)), prefix="/graphql")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "servico": SERVICO, "instancia": INSTANCIA_ID}
