# Serviço da Biblioteca: acervo, horários e regras de empréstimo, com API GraphQL.

import os
from contextlib import asynccontextmanager

import asyncpg
import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

SERVICO = "biblioteca"
INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://nexo:nexo@localhost:5432/biblioteca")
DIAS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"]

banco: asyncpg.Pool | None = None


@strawberry.type
class Livro:
    id: strawberry.ID
    titulo: str
    autor: str
    assunto: str
    ano: int
    total_exemplares: int
    disponiveis: int


@strawberry.type
class Horario:
    dia_semana: str
    abertura: str
    fechamento: str


@strawberry.type
class InfoBiblioteca:
    horarios: list[Horario]
    dias_fechada: list[str]
    prazo_emprestimo_dias: int
    limite_livros: int
    multa_por_dia: float
    regras: str


def filtro_por_palavras(termo: str | None, colunas: str) -> tuple[str, list[str]]:
    palavras = [p for p in (termo or "").split() if len(p) >= 3]
    condicoes = [f"unaccent(lower({colunas})) LIKE unaccent(lower(${i}))" for i in range(1, len(palavras) + 1)]
    return " AND ".join(condicoes) or "TRUE", [f"%{p}%" for p in palavras]


def para_horario(linha: asyncpg.Record) -> Horario:
    return Horario(
        dia_semana=DIAS[linha["dia_semana"]],
        abertura=linha["abertura"].strftime("%H:%M"),
        fechamento=linha["fechamento"].strftime("%H:%M"),
    )


@strawberry.type
class Query:
    @strawberry.field(description="Livros cujo título, autor ou assunto contém todas as palavras do termo; sem termo, todo o acervo")
    async def buscar_livros(self, termo: str | None = None) -> list[Livro]:
        where, params = filtro_por_palavras(termo, "titulo || ' ' || autor || ' ' || assunto")
        linhas = await banco.fetch(
            f"SELECT * FROM livros WHERE {where} ORDER BY disponiveis > 0 DESC, titulo LIMIT 50", *params
        )
        return [Livro(**dict(linha)) for linha in linhas]

    @strawberry.field(description="Horários de funcionamento e regras de empréstimo")
    async def info_biblioteca(self) -> InfoBiblioteca:
        horarios = await banco.fetch("SELECT * FROM horarios ORDER BY dia_semana")
        politica = await banco.fetchrow("SELECT * FROM politica WHERE id = 1")
        dias_abertos = {horario["dia_semana"] for horario in horarios}
        return InfoBiblioteca(
            horarios=[para_horario(horario) for horario in horarios],
            dias_fechada=[DIAS[dia] for dia in range(7) if dia not in dias_abertos],
            prazo_emprestimo_dias=politica["prazo_emprestimo_dias"],
            limite_livros=politica["limite_livros"],
            multa_por_dia=float(politica["multa_por_dia"]),
            regras=politica["observacoes"],
        )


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
