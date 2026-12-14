# Clientes GraphQL dos serviços: setores (Biblioteca, Acadêmico) e réplicas do Assistente.

import httpx


class ServicoIndisponivel(Exception):
    pass


class ErroNoServico(Exception):
    pass


class ClienteGraphQL:
    def __init__(self, timeout_s: float, timeout_conexao_s: float = 2):
        self.http = httpx.AsyncClient(timeout=httpx.Timeout(timeout_s, connect=timeout_conexao_s))

    async def executar(self, url: str, documento: str, variaveis: dict, cabecalhos: dict | None = None) -> dict:
        try:
            resposta = await self.http.post(
                f"{url}/graphql", json={"query": documento, "variables": variaveis}, headers=cabecalhos
            )
            resposta.raise_for_status()
        except httpx.HTTPError as erro:
            raise ServicoIndisponivel(type(erro).__name__) from erro
        corpo = resposta.json()
        if corpo.get("errors"):
            raise ErroNoServico("; ".join(e["message"] for e in corpo["errors"]))
        return corpo["data"]

    async def verificar_saude(self, url: str) -> dict:
        try:
            resposta = await self.http.get(f"{url}/health")
            resposta.raise_for_status()
            return {"ok": True, **resposta.json()}
        except httpx.HTTPError as erro:
            return {"ok": False, "url": url, "erro": type(erro).__name__}

    async def fechar(self) -> None:
        await self.http.aclose()


class Setores:
    def __init__(self, cliente: ClienteGraphQL, registro):
        self.cliente = cliente
        self.registro = registro

    async def consultar(self, servico: str, documento: str, variaveis: dict, cabecalhos: dict | None = None) -> dict:
        return await self.cliente.executar(self.registro.url(servico), documento, variaveis, cabecalhos)


class Assistentes:
    """Round robin entre as réplicas; se uma não responde, tenta a próxima (ADR-011)."""

    def __init__(self, cliente: ClienteGraphQL, urls: list[str]):
        self.cliente = cliente
        self.urls = urls
        self.proxima = 0

    async def executar(self, documento: str, variaveis: dict) -> dict:
        for _ in self.urls:
            url = self._proxima_url()
            try:
                return await self.cliente.executar(url, documento, variaveis)
            except ServicoIndisponivel:
                continue
        raise ServicoIndisponivel("nenhuma réplica do Assistente respondeu")

    def _proxima_url(self) -> str:
        url = self.urls[self.proxima]
        self.proxima = (self.proxima + 1) % len(self.urls)
        return url
