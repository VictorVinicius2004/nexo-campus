# Mutations (RF06): o Gateway repassa a alteração ao setor dono do dado, junto com o token (ADR-010).

import strawberry

from servicos import ErroNoServico, ServicoIndisponivel, Setores

REGISTRAR_EMPRESTIMO = """mutation($livroId: ID!) {
    registrarEmprestimo(livroId: $livroId) { id titulo totalExemplares disponiveis }
}"""

REGISTRAR_DEVOLUCAO = """mutation($livroId: ID!) {
    registrarDevolucao(livroId: $livroId) { id titulo totalExemplares disponiveis }
}"""

ATUALIZAR_EVENTO = """mutation($id: ID!, $entrada: EventoEntrada!) {
    atualizarEvento(id: $id, entrada: $entrada) { id titulo tipo dataInicio dataFim }
}"""


async def repassar_mutacao(setores: Setores, info: strawberry.Info, servico: str, documento: str, variaveis: dict):
    cabecalhos = {"Authorization": info.context["request"].headers.get("authorization", "")}
    try:
        dados = await setores.consultar(servico, documento, variaveis, cabecalhos)
    except ServicoIndisponivel:
        raise ValueError(f"o serviço {servico} está indisponível; nada foi alterado")
    except ErroNoServico as erro:
        raise ValueError(str(erro))
    (resultado,) = dados.values()
    return resultado
