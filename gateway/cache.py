# Cache no Redis (ADR-009): o sistema funciona sem ele; uma falha do Redis só desliga o cache.

import json
import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

log = logging.getLogger("gateway")

TTL_DADOS_S = 5 * 60
TTL_INTERPRETACAO_S = 24 * 60 * 60


class CacheRedis:
    def __init__(self, url: str):
        self.redis = Redis.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5)

    async def ler(self, chave: str):
        try:
            valor = await self.redis.get(chave)
        except RedisError as erro:
            log.warning("cache indisponível na leitura (%s)", type(erro).__name__)
            return None
        return json.loads(valor) if valor is not None else None

    async def gravar(self, chave: str, valor, ttl_s: int) -> None:
        try:
            await self.redis.set(chave, json.dumps(valor, ensure_ascii=False), ex=ttl_s)
        except RedisError as erro:
            log.warning("cache indisponível na gravação (%s)", type(erro).__name__)

    async def apagar_dados_do_servico(self, servico: str) -> int:
        try:
            chaves = [chave async for chave in self.redis.scan_iter(match=f"dados:{servico}:*")]
            return await self.redis.delete(*chaves) if chaves else 0
        except RedisError as erro:
            log.warning("cache indisponível na invalidação (%s)", type(erro).__name__)
            return 0

    async def fechar(self) -> None:
        await self.redis.aclose()


class SemCache:
    async def ler(self, chave: str):
        return None

    async def gravar(self, chave: str, valor, ttl_s: int) -> None:
        pass

    async def apagar_dados_do_servico(self, servico: str) -> int:
        return 0

    async def fechar(self) -> None:
        pass


def criar_cache(url: str | None) -> CacheRedis | SemCache:
    return CacheRedis(url) if url else SemCache()


def chave_dos_dados(servico: str, consulta: str, parametros: dict) -> str:
    return f"dados:{servico}:{consulta}:{json.dumps(parametros, sort_keys=True, ensure_ascii=False)}"


def chave_da_interpretacao(pergunta: str, hoje: str) -> str:
    return f"interp:{hoje}:{' '.join(pergunta.lower().split())}"
