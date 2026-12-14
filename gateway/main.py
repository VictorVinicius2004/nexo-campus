# Gateway: ponto único de entrada da API; monta as dependências e expõe o schema GraphQL público.

import asyncio
import logging
import os
from contextlib import asynccontextmanager

import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter
from strawberry.scalars import JSON

from cache import criar_cache
from catalogo import ConsultaPedida, validar
from consultas import executar_consultas
from eventos import consumir_eventos
from mutacoes import ATUALIZAR_EVENTO, REGISTRAR_DEVOLUCAO, REGISTRAR_EMPRESTIMO, repassar_mutacao
from pergunta import Pergunta
from registro import Registro
from servicos import Assistentes, ClienteGraphQL, Setores
from tipos import ConsultaDisponivel, ConsultaEntrada, Parametro, Resposta, ResultadoConsultas

INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
RABBITMQ_URL = os.getenv("RABBITMQ_URL")
ASSISTENTE_URLS = [url.strip() for url in os.getenv("ASSISTENTE_URLS", "http://localhost:8003").split(",")]

cliente_setores = ClienteGraphQL(timeout_s=float(os.getenv("TIMEOUT_SERVICOS_S", "3")))
cliente_assistentes = ClienteGraphQL(timeout_s=float(os.getenv("TIMEOUT_ASSISTENTE_S", "12")))
registro = Registro()
setores = Setores(cliente_setores, registro)
assistentes = Assistentes(cliente_assistentes, ASSISTENTE_URLS)
cache = criar_cache(os.getenv("REDIS_URL"))


def catalogo_publico() -> list[ConsultaDisponivel]:
    return [
        ConsultaDisponivel(
            id=c.id,
            servico=c.servico,
            descricao=c.descricao,
            parametros=[Parametro(nome=p.nome, descricao=p.descricao, obrigatorio=p.obrigatorio) for p in c.parametros],
        )
        for c in registro.catalogo.values()
    ]


pergunta = Pergunta(setores, assistentes, cache, catalogo_publico)


@strawberry.type
class Query:
    @strawberry.field(description="RF01, RF02, RF04, RF05: pergunta em linguagem natural")
    async def perguntar(self, texto: str) -> Resposta:
        return await pergunta.responder(texto)

    @strawberry.field(description="RNF01: catálogo fechado de consultas, usado pela IA e pelo modo cru")
    def catalogo(self) -> list[ConsultaDisponivel]:
        return catalogo_publico()

    @strawberry.field(description="RF03, RF04: modo cru, executa até 3 consultas do catálogo em paralelo, sem IA")
    async def consultar(self, consultas: list[ConsultaEntrada]) -> ResultadoConsultas:
        pedidas = [ConsultaPedida(id=c.id, parametros=c.parametros or {}) for c in consultas]
        if erros := validar(pedidas, registro.catalogo):
            raise ValueError("; ".join(erros))
        return await executar_consultas(setores, cache, pedidas)


@strawberry.input
class EventoEntrada:
    titulo: str | None = None
    data_inicio: str | None = None
    data_fim: str | None = None


@strawberry.type
class Mutation:
    @strawberry.mutation(description="RF06: registra um empréstimo; exige Authorization: Bearer <token da biblioteca>")
    async def registrar_emprestimo(self, info: strawberry.Info, livro_id: strawberry.ID) -> JSON:
        return await repassar_mutacao(setores, info, "biblioteca", REGISTRAR_EMPRESTIMO, {"livroId": livro_id})

    @strawberry.mutation(description="RF06: registra uma devolução; exige Authorization: Bearer <token da biblioteca>")
    async def registrar_devolucao(self, info: strawberry.Info, livro_id: strawberry.ID) -> JSON:
        return await repassar_mutacao(setores, info, "biblioteca", REGISTRAR_DEVOLUCAO, {"livroId": livro_id})

    @strawberry.mutation(description="RF06: altera um evento do calendário; exige Authorization: Bearer <token da secretaria>")
    async def atualizar_evento(self, info: strawberry.Info, id: strawberry.ID, entrada: EventoEntrada) -> JSON:
        variaveis = {"id": id, "entrada": {"titulo": entrada.titulo, "dataInicio": entrada.data_inicio, "dataFim": entrada.data_fim}}
        return await repassar_mutacao(setores, info, "academico", ATUALIZAR_EVENTO, variaveis)


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    consumidor = asyncio.create_task(consumir_eventos(RABBITMQ_URL, cache, registro)) if RABBITMQ_URL else None
    yield
    if consumidor is not None:
        consumidor.cancel()
    await cliente_setores.fechar()
    await cliente_assistentes.fechar()
    await cache.fechar()


app = FastAPI(title="Nexo Campus: gateway", lifespan=ciclo_de_vida)
app.include_router(GraphQLRouter(strawberry.Schema(query=Query, mutation=Mutation)), prefix="/graphql")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "servico": "gateway", "instancia": INSTANCIA_ID}


@app.get("/status")
async def status() -> dict:
    servicos = {**registro.servicos(), **{f"assistente{i}": url for i, url in enumerate(ASSISTENTE_URLS, start=1)}}
    saudes = await asyncio.gather(*(_saude(url) for url in servicos.values()))
    return {"gateway": INSTANCIA_ID, "servicos": dict(zip(servicos, saudes))}


async def _saude(url: str | None) -> dict:
    if url is None:
        return {"ok": False, "erro": "sem anúncio recente"}
    return await cliente_setores.verificar_saude(url)
