# Serviço Acadêmico: calendário acadêmico e setores do campus, com API GraphQL.

import os
from contextlib import asynccontextmanager
from datetime import date

import asyncpg
import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

SERVICO = "academico"
INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://nexo:nexo@localhost:5432/academico")

banco: asyncpg.Pool | None = None


@strawberry.type
class EventoAcademico:
    id: strawberry.ID
    titulo: str
    tipo: str
    data_inicio: str
    data_fim: str


@strawberry.type
class Setor:
    id: strawberry.ID
    nome: str
    local: str
    horario_atendimento: str
    contato: str
    descricao: str


def filtro_por_palavras(termo: str | None, colunas: str, inicio: int = 1) -> tuple[list[str], list]:
    palavras = [p for p in (termo or "").split() if len(p) >= 3]
    condicoes = [
        f"unaccent(lower({colunas})) LIKE unaccent(lower(${i}))"
        for i in range(inicio, inicio + len(palavras))
    ]
    return condicoes, [f"%{p}%" for p in palavras]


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
        if (d := ler_data(desde, "desde")) is not None:
            params.append(d)
            condicoes.append(f"data_fim >= ${len(params)}")
        if (a := ler_data(ate, "ate")) is not None:
            params.append(a)
            condicoes.append(f"data_inicio <= ${len(params)}")
        where = " AND ".join(condicoes) or "TRUE"
        linhas = await banco.fetch(f"SELECT * FROM eventos WHERE {where} ORDER BY data_inicio", *params)
        return [
            EventoAcademico(
                id=l["id"], titulo=l["titulo"], tipo=l["tipo"],
                data_inicio=l["data_inicio"].isoformat(), data_fim=l["data_fim"].isoformat(),
            )
            for l in linhas
        ]

    @strawberry.field(description="Setores do campus: local, horário de atendimento e contato")
    async def setores(self, termo: str | None = None) -> list[Setor]:
        condicoes, params = filtro_por_palavras(termo, "nome || ' ' || descricao")
        where = " AND ".join(condicoes) or "TRUE"
        linhas = await banco.fetch(f"SELECT * FROM setores WHERE {where} ORDER BY nome", *params)
        return [Setor(**dict(l)) for l in linhas]


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    global banco
    banco = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=5)
    yield
    await banco.close()


app = FastAPI(title=f"Nexo Campus: {SERVICO}", lifespan=ciclo_de_vida)
app.include_router(GraphQLRouter(strawberry.Schema(query=Query)), prefix="/graphql")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "servico": SERVICO, "instancia": INSTANCIA_ID}
