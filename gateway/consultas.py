# Execução das consultas do catálogo nos serviços dos setores, em paralelo e com resposta parcial.

import asyncio

from cache import TTL_DADOS_S, chave_dos_dados
from catalogo import ConsultaPedida
from servicos import ErroNoServico, ServicoIndisponivel, Setores
from tipos import ConsultaExecutada, ResultadoConsultas


async def executar_consultas(setores: Setores, cache, pedidas: list[ConsultaPedida]) -> ResultadoConsultas:
    executadas = await asyncio.gather(*(_executar(setores, cache, pedida) for pedida in pedidas))
    indisponiveis = sorted({c.servico for c in executadas if not c.servico_disponivel})
    return ResultadoConsultas(consultas_executadas=list(executadas), servicos_indisponiveis=indisponiveis)


async def _executar(setores: Setores, cache, pedida: ConsultaPedida) -> ConsultaExecutada:
    consulta = setores.registro.catalogo[pedida.id]
    chave = chave_dos_dados(consulta.servico, pedida.id, pedida.parametros)
    if (dados_em_cache := await cache.ler(chave)) is not None:
        return _resultado(pedida, consulta.servico, dados=dados_em_cache, origem="cache")
    try:
        dados = _unico_campo(await setores.consultar(consulta.servico, consulta.documento, pedida.parametros))
        await cache.gravar(chave, dados, TTL_DADOS_S)
        return _resultado(pedida, consulta.servico, dados=dados)
    except ServicoIndisponivel as erro:
        return _resultado(pedida, consulta.servico, erro=f"serviço indisponível ({erro})", servico_disponivel=False)
    except ErroNoServico as erro:
        return _resultado(pedida, consulta.servico, erro=str(erro))


def _unico_campo(dados: dict):
    (valor,) = dados.values()
    return valor


def _resultado(
    pedida: ConsultaPedida,
    servico: str,
    *,
    dados=None,
    erro: str | None = None,
    servico_disponivel: bool = True,
    origem: str = "servico",
) -> ConsultaExecutada:
    return ConsultaExecutada(
        id=pedida.id,
        servico=servico,
        parametros=pedida.parametros,
        origem=origem,
        servico_disponivel=servico_disponivel,
        ok=erro is None,
        dados=dados,
        erro=erro,
    )
