# Execução das consultas do catálogo nos serviços dos setores, em paralelo e com resposta parcial.

import asyncio

from catalogo import CATALOGO, ConsultaPedida
from servicos import ErroNoServico, ServicoIndisponivel, Setores
from tipos import ConsultaExecutada, ResultadoConsultas


async def executar_consultas(setores: Setores, pedidas: list[ConsultaPedida]) -> ResultadoConsultas:
    executadas = await asyncio.gather(*(_executar(setores, pedida) for pedida in pedidas))
    indisponiveis = sorted({c.servico for c in executadas if not c.servico_disponivel})
    return ResultadoConsultas(consultas_executadas=list(executadas), servicos_indisponiveis=indisponiveis)


async def _executar(setores: Setores, pedida: ConsultaPedida) -> ConsultaExecutada:
    consulta = CATALOGO[pedida.id]
    try:
        dados = await setores.consultar(consulta.servico, consulta.documento, pedida.parametros)
        return _resultado(pedida, consulta.servico, dados=_unico_campo(dados))
    except ServicoIndisponivel as erro:
        return _resultado(pedida, consulta.servico, erro=f"serviço indisponível ({erro})", servico_disponivel=False)
    except ErroNoServico as erro:
        return _resultado(pedida, consulta.servico, erro=str(erro))


def _unico_campo(dados: dict):
    (valor,) = dados.values()
    return valor


def _resultado(
    pedida: ConsultaPedida, servico: str, *, dados=None, erro: str | None = None, servico_disponivel: bool = True
) -> ConsultaExecutada:
    return ConsultaExecutada(
        id=pedida.id,
        servico=servico,
        parametros=pedida.parametros,
        origem="servico",
        servico_disponivel=servico_disponivel,
        ok=erro is None,
        dados=dados,
        erro=erro,
    )
