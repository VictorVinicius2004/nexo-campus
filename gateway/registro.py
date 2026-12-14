# Registro de serviços (descoberta): montado com os anúncios que cada setor publica no RabbitMQ a cada 10 s.
# O catálogo aprendido fica guardado mesmo se o setor cair, para a resposta parcial avisar o que faltou (RF04).
# Endereços sem anúncio recente saem do round robin; se nenhum estiver recente (ex.: RabbitMQ fora),
# usa o último conhecido e a própria chamada decide se o setor está no ar.

import logging
import re
import time

from catalogo import Consulta, Parametro
from servicos import ServicoIndisponivel

log = logging.getLogger("gateway")

VALIDADE_DO_ANUNCIO_S = 30
ESCRITA = re.compile(r"\b(mutation|subscription)\b")


class Registro:
    def __init__(self):
        self.catalogo: dict[str, Consulta] = {}
        self.instancias: dict[str, dict[str, float]] = {}
        self.proxima: dict[str, int] = {}

    def registrar_anuncio(self, servico: str, anuncio: dict) -> None:
        novo_servico = servico not in self.instancias
        self.instancias.setdefault(servico, {})[anuncio["url"]] = time.monotonic()
        for item in anuncio["catalogo"]:
            self._registrar_consulta(servico, item)
        if novo_servico:
            log.info("serviço %s descoberto em %s", servico, anuncio["url"])

    def url(self, servico: str) -> str:
        urls = self._urls(servico)
        if not urls:
            raise ServicoIndisponivel("serviço não descoberto")
        indice = self.proxima.get(servico, 0) % len(urls)
        self.proxima[servico] = indice + 1
        return urls[indice]

    def servicos(self) -> dict[str, str]:
        return {servico: self._urls(servico)[0] for servico in self.instancias}

    def _urls(self, servico: str) -> list[str]:
        vistas = self.instancias.get(servico, {})
        limite = time.monotonic() - VALIDADE_DO_ANUNCIO_S
        vivas = sorted(url for url, visto_em in vistas.items() if visto_em >= limite)
        return vivas or sorted(vistas, key=vistas.get)[-1:]

    def _registrar_consulta(self, servico: str, item: dict) -> None:
        dono_atual = self.catalogo.get(item["id"])
        if dono_atual is not None and dono_atual.servico != servico:
            log.warning("consulta %s de %s ignorada: já pertence a %s", item["id"], servico, dono_atual.servico)
            return
        if not item["documento"].lstrip().startswith("query") or ESCRITA.search(item["documento"]):
            log.warning("consulta %s de %s ignorada: só consultas de leitura entram no catálogo", item["id"], servico)
            return
        self.catalogo[item["id"]] = Consulta(
            id=item["id"],
            servico=servico,
            descricao=item["descricao"],
            documento=item["documento"],
            parametros=[Parametro(p["nome"], p["descricao"], p.get("obrigatorio", False)) for p in item["parametros"]],
        )
