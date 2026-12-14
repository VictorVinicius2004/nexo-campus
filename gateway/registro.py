# Registro de serviços (descoberta): montado com os anúncios que cada setor publica no RabbitMQ a cada 10 s.
# O catálogo aprendido fica guardado mesmo se o setor cair, para a resposta parcial avisar o que faltou (RF04);
# já o endereço de cada instância expira se ela parar de anunciar.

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
        vivas = self._urls_vivas(servico)
        if not vivas:
            raise ServicoIndisponivel("sem anúncio recente")
        indice = self.proxima.get(servico, 0) % len(vivas)
        self.proxima[servico] = indice + 1
        return vivas[indice]

    def servicos(self) -> dict[str, str | None]:
        return {servico: next(iter(self._urls_vivas(servico)), None) for servico in self.instancias}

    def _urls_vivas(self, servico: str) -> list[str]:
        limite = time.monotonic() - VALIDADE_DO_ANUNCIO_S
        return sorted(url for url, visto_em in self.instancias.get(servico, {}).items() if visto_em >= limite)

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
