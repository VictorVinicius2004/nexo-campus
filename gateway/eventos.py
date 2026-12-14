# Consumidor de eventos do RabbitMQ: anúncios alimentam o registro de serviços; alterações (RF07) apagam o cache do setor.

import asyncio
import json
import logging

import aio_pika
from aio_pika.exceptions import AMQPException

log = logging.getLogger("gateway")

TROCA = "nexo.eventos"
ESPERA_PARA_RECONECTAR_S = 5


async def consumir_eventos(url: str, cache, registro) -> None:
    while True:
        try:
            await _consumir(url, cache, registro)
        except (AMQPException, OSError) as erro:
            log.warning("RabbitMQ indisponível (%s); nova tentativa em %d s", type(erro).__name__, ESPERA_PARA_RECONECTAR_S)
            await asyncio.sleep(ESPERA_PARA_RECONECTAR_S)


async def _consumir(url: str, cache, registro) -> None:
    async with await aio_pika.connect_robust(url) as conexao:
        canal = await conexao.channel()
        troca = await canal.declare_exchange(TROCA, aio_pika.ExchangeType.TOPIC, durable=True)
        fila = await canal.declare_queue(exclusive=True)
        await fila.bind(troca, routing_key="#")
        log.info("consumindo eventos de %s", TROCA)
        async with fila.iterator() as mensagens:
            async for mensagem in mensagens:
                async with mensagem.process():
                    await _tratar(mensagem.body, cache, registro)


async def _tratar(corpo: bytes, cache, registro) -> None:
    try:
        evento = json.loads(corpo)
        if evento["tipo"] == "anuncio":
            registro.registrar_anuncio(evento["servico"], evento["dados"])
        else:
            await _invalidar_cache(evento, cache)
    except (ValueError, KeyError, TypeError, AttributeError) as erro:
        log.warning("evento malformado ignorado (%s)", type(erro).__name__)


async def _invalidar_cache(evento: dict, cache) -> None:
    apagadas = await cache.apagar_dados_do_servico(evento["servico"])
    log.info("evento %s.%s recebido: %d chaves do cache apagadas", evento["servico"], evento["tipo"], apagadas)
