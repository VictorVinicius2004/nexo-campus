# Publicação no RabbitMQ: eventos de alteração (RF07) e o anúncio periódico do serviço (descoberta de serviços).
# A alteração já está gravada no banco: se o RabbitMQ falhar, só registra no log, e o cache antigo expira pelo TTL (RNF05).

import asyncio
import json
import logging
from datetime import datetime, timezone

import aio_pika
from aio_pika.exceptions import AMQPException

log = logging.getLogger("eventos")

TROCA = "nexo.eventos"
ESPERA_MAXIMA_S = 2
INTERVALO_DO_ANUNCIO_S = 10


class PublicadorRabbitMQ:
    def __init__(self, url: str, servico: str):
        self.url = url
        self.servico = servico
        self.troca: aio_pika.abc.AbstractExchange | None = None

    async def publicar(self, tipo: str, dados: dict) -> None:
        evento = {"servico": self.servico, "tipo": tipo, "dados": dados, "quando": datetime.now(timezone.utc).isoformat()}
        try:
            await asyncio.wait_for(self._enviar(tipo, evento), timeout=ESPERA_MAXIMA_S)
        except (AMQPException, RuntimeError, OSError, TimeoutError) as erro:
            log.warning("evento %s não publicado (%s)", tipo, type(erro).__name__)

    async def _enviar(self, tipo: str, evento: dict) -> None:
        troca = await self._troca()
        mensagem = aio_pika.Message(json.dumps(evento).encode(), content_type="application/json")
        await troca.publish(mensagem, routing_key=f"{self.servico}.{tipo}")

    async def _troca(self) -> aio_pika.abc.AbstractExchange:
        if self.troca is None:
            conexao = await aio_pika.connect_robust(self.url)
            canal = await conexao.channel()
            self.troca = await canal.declare_exchange(TROCA, aio_pika.ExchangeType.TOPIC, durable=True)
        return self.troca


class SemPublicador:
    async def publicar(self, tipo: str, dados: dict) -> None:
        log.warning("evento %s não publicado (RabbitMQ não configurado)", tipo)


def criar_publicador(url: str | None, servico: str) -> PublicadorRabbitMQ | SemPublicador:
    return PublicadorRabbitMQ(url, servico) if url else SemPublicador()


async def anunciar_periodicamente(publicador, anuncio: dict) -> None:
    while True:
        await publicador.publicar("anuncio", anuncio)
        await asyncio.sleep(INTERVALO_DO_ANUNCIO_S)
