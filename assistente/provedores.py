# Provedores de IA atrás da mesma interface, com fallback em cadeia e circuit breaker (ADR-008).

import asyncio
import json
import logging
import time
from dataclasses import dataclass

import httpx

log = logging.getLogger("assistente")


class TodosOsProvedoresFalharam(Exception):
    pass


@dataclass
class RespostaDaIA:
    conteudo: dict
    provedor: str


class Gemini:
    nome = "gemini"

    def __init__(self, chave: str, modelo: str):
        self.chave = chave
        self.modelo = modelo

    async def gerar(self, http: httpx.AsyncClient, instrucoes: str, mensagem: str) -> str:
        resposta = await http.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.modelo}:generateContent",
            headers={"x-goog-api-key": self.chave},
            json={
                "systemInstruction": {"parts": [{"text": instrucoes}]},
                "contents": [{"role": "user", "parts": [{"text": mensagem}]}],
                "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
            },
        )
        resposta.raise_for_status()
        return resposta.json()["candidates"][0]["content"]["parts"][0]["text"]


class Groq:
    nome = "groq"

    def __init__(self, chave: str, modelo: str):
        self.chave = chave
        self.modelo = modelo

    async def gerar(self, http: httpx.AsyncClient, instrucoes: str, mensagem: str) -> str:
        resposta = await http.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.chave}"},
            json={
                "model": self.modelo,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": instrucoes},
                    {"role": "user", "content": mensagem},
                ],
            },
        )
        resposta.raise_for_status()
        return resposta.json()["choices"][0]["message"]["content"]


def _descrever(erro: httpx.HTTPError) -> str:
    if isinstance(erro, httpx.HTTPStatusError):
        return f"HTTP {erro.response.status_code}"
    return type(erro).__name__


class Disjuntor:
    def __init__(self, segundos_aberto: float):
        self.segundos_aberto = segundos_aberto
        self.aberto_ate = 0.0

    def fechado(self) -> bool:
        return time.monotonic() >= self.aberto_ate

    def abrir(self) -> None:
        self.aberto_ate = time.monotonic() + self.segundos_aberto


class CadeiaDeProvedores:
    def __init__(self, provedores: list, timeout_s: float, max_simultaneas: int, disjuntor_s: float):
        self.provedores = provedores
        self.disjuntores = {p.nome: Disjuntor(disjuntor_s) for p in provedores}
        self.semaforo = asyncio.Semaphore(max_simultaneas)
        self.http = httpx.AsyncClient(timeout=timeout_s)

    async def gerar_json(self, instrucoes: str, mensagem: str) -> RespostaDaIA:
        async with self.semaforo:
            for provedor in self.provedores:
                if self.disjuntores[provedor.nome].fechado():
                    resposta = await self._tentar(provedor, instrucoes, mensagem)
                    if resposta is not None:
                        return resposta
        raise TodosOsProvedoresFalharam("nenhum provedor de IA respondeu")

    async def _tentar(self, provedor, instrucoes: str, mensagem: str) -> RespostaDaIA | None:
        try:
            texto = await provedor.gerar(self.http, instrucoes, mensagem)
            return RespostaDaIA(conteudo=json.loads(texto), provedor=provedor.nome)
        except httpx.HTTPError as erro:
            log.warning("%s indisponível (%s): disjuntor aberto", provedor.nome, _descrever(erro))
            self.disjuntores[provedor.nome].abrir()
        except (json.JSONDecodeError, KeyError, IndexError):
            log.warning("%s devolveu uma resposta fora do formato", provedor.nome)
        return None

    async def fechar(self) -> None:
        await self.http.aclose()
