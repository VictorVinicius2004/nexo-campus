# Serviço Assistente: interpreta perguntas e redige respostas com IA (stateless, replicável).

import logging
import os
from contextlib import asynccontextmanager

import strawberry
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter
from strawberry.scalars import JSON

from prompts import INSTRUCOES_INTERPRETAR, INSTRUCOES_REDIGIR, mensagem_interpretar, mensagem_redigir
from provedores import CadeiaDeProvedores, Gemini, Groq

SERVICO = "assistente"
INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def criar_provedores() -> list:
    disponiveis = {
        "gemini": lambda: Gemini(os.environ["GEMINI_API_KEY"], os.getenv("GEMINI_MODELO", "gemini-3.5-flash")),
        "groq": lambda: Groq(os.environ["GROQ_API_KEY"], os.getenv("GROQ_MODELO", "openai/gpt-oss-120b")),
    }
    ordem = os.getenv("IA_PROVEDORES", "groq,gemini").split(",")
    return [disponiveis[nome.strip()]() for nome in ordem]


ia = CadeiaDeProvedores(
    criar_provedores(),
    timeout_s=float(os.getenv("IA_TIMEOUT_S", "5")),
    max_simultaneas=int(os.getenv("IA_MAX_SIMULTANEAS", "4")),
    disjuntor_s=float(os.getenv("IA_DISJUNTOR_S", "60")),
)


@strawberry.type
class Interpretacao:
    consultas: JSON
    provedor_ia: str
    instancia: str


@strawberry.type
class Redacao:
    texto: str
    provedor_ia: str
    instancia: str


@strawberry.type
class Query:
    @strawberry.field(description="Traduz a pergunta em consultas do catálogo (lista vazia = fora do escopo)")
    async def interpretar(self, pergunta: str, catalogo: JSON, hoje: str) -> Interpretacao:
        resposta = await ia.gerar_json(INSTRUCOES_INTERPRETAR, mensagem_interpretar(pergunta, catalogo, hoje))
        return Interpretacao(
            consultas=resposta.conteudo.get("consultas", []),
            provedor_ia=resposta.provedor,
            instancia=INSTANCIA_ID,
        )

    @strawberry.field(description="Redige a resposta usando somente os dados das consultas")
    async def redigir(self, pergunta: str, dados: JSON, servicos_indisponiveis: list[str], hoje: str) -> Redacao:
        mensagem = mensagem_redigir(pergunta, dados, servicos_indisponiveis, hoje)
        resposta = await ia.gerar_json(INSTRUCOES_REDIGIR, mensagem)
        return Redacao(texto=resposta.conteudo["texto"], provedor_ia=resposta.provedor, instancia=INSTANCIA_ID)


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    yield
    await ia.fechar()


app = FastAPI(title=f"Nexo Campus: {SERVICO}", lifespan=ciclo_de_vida)
app.include_router(GraphQLRouter(strawberry.Schema(query=Query)), prefix="/graphql")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "servico": SERVICO, "instancia": INSTANCIA_ID}
