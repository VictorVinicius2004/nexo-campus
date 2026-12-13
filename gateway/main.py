# Gateway: ponto único de entrada da API, orquestra as consultas aos serviços.

import asyncio
import os
from contextlib import asynccontextmanager

import httpx
import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter
from strawberry.scalars import JSON

from catalogo import CATALOGO, validar

INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")
TIMEOUT_S = float(os.getenv("TIMEOUT_SERVICOS_S", "3"))

URLS_SETORES = {
    "biblioteca": os.getenv("BIBLIOTECA_URL", "http://localhost:8001"),
    "academico": os.getenv("ACADEMICO_URL", "http://localhost:8002"),
}

ASSISTENTE_URLS = [
    url.strip()
    for url in os.getenv("ASSISTENTE_URLS", "http://localhost:8003").split(",")
    if url.strip()
]

SERVICOS = dict(URLS_SETORES)
for i, url in enumerate(ASSISTENTE_URLS, start=1):
    SERVICOS[f"assistente{i}"] = url

cliente: httpx.AsyncClient | None = None


class ServicoIndisponivel(Exception):
    pass


async def chamar_graphql(servico: str, documento: str, variaveis: dict) -> dict:
    try:
        resposta = await cliente.post(
            f"{URLS_SETORES[servico]}/graphql", json={"query": documento, "variables": variaveis}
        )
        resposta.raise_for_status()
    except httpx.HTTPError as erro:
        raise ServicoIndisponivel(type(erro).__name__) from erro
    corpo = resposta.json()
    if corpo.get("errors"):
        raise ValueError("; ".join(e["message"] for e in corpo["errors"]))
    return corpo["data"]


@strawberry.type
class Parametro:
    nome: str
    descricao: str
    obrigatorio: bool


@strawberry.type
class ConsultaDisponivel:
    id: str
    servico: str
    descricao: str
    parametros: list[Parametro]


@strawberry.input
class ConsultaEntrada:
    id: str
    parametros: JSON | None = None


@strawberry.type
class ConsultaExecutada:
    id: str
    servico: str
    parametros: JSON | None
    origem: str
    ok: bool
    dados: JSON | None
    erro: str | None


@strawberry.type
class ResultadoConsultas:
    consultas_executadas: list[ConsultaExecutada]
    servicos_indisponiveis: list[str]


async def executar(id_: str, parametros: dict | None) -> ConsultaExecutada:
    consulta = CATALOGO[id_]
    resultado = dict(id=id_, servico=consulta.servico, parametros=parametros, origem="servico")
    try:
        dados = await chamar_graphql(consulta.servico, consulta.documento, parametros or {})
        return ConsultaExecutada(**resultado, ok=True, dados=next(iter(dados.values())), erro=None)
    except ServicoIndisponivel as erro:
        return ConsultaExecutada(**resultado, ok=False, dados=None, erro=f"serviço indisponível ({erro})")
    except ValueError as erro:
        return ConsultaExecutada(**resultado, ok=False, dados=None, erro=str(erro))


async def executar_consultas(consultas: list[tuple[str, dict | None]]) -> ResultadoConsultas:
    executadas = await asyncio.gather(*(executar(id_, p) for id_, p in consultas))
    indisponiveis = sorted({c.servico for c in executadas if c.erro and c.erro.startswith("serviço indisponível")})
    return ResultadoConsultas(consultas_executadas=list(executadas), servicos_indisponiveis=indisponiveis)


@strawberry.type
class Query:
    @strawberry.field(description="Catálogo fechado de consultas (RNF01), usado pela IA e pelo modo cru")
    def catalogo(self) -> list[ConsultaDisponivel]:
        return [
            ConsultaDisponivel(
                id=c.id,
                servico=c.servico,
                descricao=c.descricao,
                parametros=[
                    Parametro(nome=p.nome, descricao=p.descricao, obrigatorio=p.obrigatorio)
                    for p in c.parametros
                ],
            )
            for c in CATALOGO.values()
        ]

    @strawberry.field(description="Modo cru (RF03): executa consultas do catálogo em paralelo, sem IA")
    async def consultar(self, consultas: list[ConsultaEntrada]) -> ResultadoConsultas:
        pedidas = [(c.id, c.parametros) for c in consultas]
        if erros := validar(pedidas):
            raise ValueError("; ".join(erros))
        return await executar_consultas(pedidas)


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    global cliente
    cliente = httpx.AsyncClient(timeout=TIMEOUT_S)
    yield
    await cliente.aclose()


app = FastAPI(title="Nexo Campus: gateway", lifespan=ciclo_de_vida)
app.include_router(GraphQLRouter(strawberry.Schema(query=Query)), prefix="/graphql")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "servico": "gateway", "instancia": INSTANCIA_ID}


async def checar(nome: str, url: str) -> tuple[str, dict]:
    try:
        resposta = await cliente.get(f"{url}/health")
        resposta.raise_for_status()
        return nome, {"ok": True, **resposta.json()}
    except httpx.HTTPError as erro:
        return nome, {"ok": False, "url": url, "erro": type(erro).__name__}


@app.get("/status")
async def status() -> dict:
    resultados = await asyncio.gather(*(checar(nome, url) for nome, url in SERVICOS.items()))
    return {"gateway": INSTANCIA_ID, "servicos": dict(resultados)}
