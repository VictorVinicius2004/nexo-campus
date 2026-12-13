# Gateway: ponto único de entrada da API.

import asyncio
import os

import httpx
from fastapi import FastAPI

INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")
TIMEOUT_S = float(os.getenv("TIMEOUT_SERVICOS_S", "3"))

SERVICOS = {
    "biblioteca": os.getenv("BIBLIOTECA_URL", "http://localhost:8001"),
    "academico": os.getenv("ACADEMICO_URL", "http://localhost:8002"),
}

ASSISTENTE_URLS = [
    url.strip()
    for url in os.getenv("ASSISTENTE_URLS", "http://localhost:8003").split(",")
    if url.strip()
]
for i, url in enumerate(ASSISTENTE_URLS, start=1):
    SERVICOS[f"assistente{i}"] = url

app = FastAPI(title="Nexo Campus: gateway")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "servico": "gateway", "instancia": INSTANCIA_ID}


async def checar(cliente: httpx.AsyncClient, nome: str, url: str) -> tuple[str, dict]:
    try:
        resposta = await cliente.get(f"{url}/health")
        resposta.raise_for_status()
        return nome, {"ok": True, **resposta.json()}
    except httpx.HTTPError as erro:
        return nome, {"ok": False, "url": url, "erro": type(erro).__name__}


@app.get("/status")
async def status() -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT_S) as cliente:
        resultados = await asyncio.gather(
            *(checar(cliente, nome, url) for nome, url in SERVICOS.items())
        )
    return {"gateway": INSTANCIA_ID, "servicos": dict(resultados)}
