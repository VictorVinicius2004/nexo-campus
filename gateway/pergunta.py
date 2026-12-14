# Fluxo da pergunta em linguagem natural: interpretar (IA), consultar (Gateway), redigir (IA).

from datetime import datetime
from zoneinfo import ZoneInfo

from cache import TTL_INTERPRETACAO_S, chave_da_interpretacao
from catalogo import ConsultaPedida, descrever_para_ia, validar
from consultas import executar_consultas
from servicos import Assistentes, ErroNoServico, ServicoIndisponivel, Setores
from tipos import ModoResposta, Resposta, ResultadoConsultas, UsoDaIA

TAMANHO_MAXIMO = 300

DIAS_DA_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]

INTERPRETAR = """query($pergunta: String!, $catalogo: JSON!, $hoje: String!) {
    interpretar(pergunta: $pergunta, catalogo: $catalogo, hoje: $hoje) { consultas provedorIa instancia }
}"""

REDIGIR = """query($pergunta: String!, $dados: JSON!, $servicosIndisponiveis: [String!]!, $hoje: String!) {
    redigir(pergunta: $pergunta, dados: $dados, servicosIndisponiveis: $servicosIndisponiveis, hoje: $hoje) {
        texto provedorIa instancia
    }
}"""

IA_INDISPONIVEL = "Não foi possível usar a IA agora. Escolha uma das consultas abaixo."
NAO_ENTENDI = "Não entendi a pergunta ou ela está fora do que sei responder. Escolha uma das consultas abaixo."
FALHA_NA_REDACAO = "Não foi possível redigir a resposta. Veja abaixo os dados encontrados."


class Pergunta:
    def __init__(self, setores: Setores, assistentes: Assistentes, cache, catalogo_publico):
        self.setores = setores
        self.assistentes = assistentes
        self.cache = cache
        self.catalogo_publico = catalogo_publico

    async def responder(self, texto: str) -> Resposta:
        if not texto.strip() or len(texto) > TAMANHO_MAXIMO:
            raise ValueError(f"a pergunta deve ter entre 1 e {TAMANHO_MAXIMO} caracteres")
        chave = chave_da_interpretacao(texto, _hoje())
        try:
            interpretacao = await self._interpretar(texto, chave)
        except (ServicoIndisponivel, ErroNoServico):
            return self._escolha_manual(IA_INDISPONIVEL, uso_da_ia=[])

        uso_da_ia = [_uso("interpretar", interpretacao)]
        pedidas = _consultas_pedidas(interpretacao["consultas"])
        if pedidas is None or validar(pedidas, self.setores.registro.catalogo):
            return self._escolha_manual(NAO_ENTENDI, uso_da_ia)

        await self.cache.gravar(chave, interpretacao, TTL_INTERPRETACAO_S)
        resultado = await executar_consultas(self.setores, self.cache, pedidas)
        return await self._redigir(texto, resultado, uso_da_ia)

    async def _interpretar(self, texto: str, chave: str) -> dict:
        if (em_cache := await self.cache.ler(chave)) is not None:
            return {**em_cache, "provedorIa": "cache", "instancia": "redis"}
        catalogo = descrever_para_ia(self.setores.registro.catalogo)
        resposta = await self.assistentes.executar(INTERPRETAR, _variaveis_interpretar(texto, catalogo))
        return resposta["interpretar"]

    async def _redigir(self, texto: str, resultado: ResultadoConsultas, uso_da_ia: list[UsoDaIA]) -> Resposta:
        try:
            redacao = await self.assistentes.executar(REDIGIR, _variaveis_redigir(texto, resultado))
        except (ServicoIndisponivel, ErroNoServico):
            return _resposta(ModoResposta.DADOS_CRUS, FALHA_NA_REDACAO, resultado, uso_da_ia)
        uso_completo = [*uso_da_ia, _uso("redigir", redacao["redigir"])]
        return _resposta(ModoResposta.IA, redacao["redigir"]["texto"], resultado, uso_completo)

    def _escolha_manual(self, mensagem: str, uso_da_ia: list[UsoDaIA]) -> Resposta:
        return Resposta(
            modo=ModoResposta.ESCOLHA_MANUAL,
            texto=mensagem,
            consultas_executadas=[],
            servicos_indisponiveis=[],
            sugestoes=self.catalogo_publico(),
            uso_da_ia=uso_da_ia,
        )


def _hoje() -> str:
    agora = datetime.now(ZoneInfo("America/Sao_Paulo"))
    return f"{agora.date().isoformat()} ({DIAS_DA_SEMANA[agora.weekday()]})"


def _variaveis_interpretar(texto: str, catalogo: list[dict]) -> dict:
    return {"pergunta": texto, "catalogo": catalogo, "hoje": _hoje()}


def _variaveis_redigir(texto: str, resultado: ResultadoConsultas) -> dict:
    dados = [
        {"consulta": c.id, "parametros": c.parametros, "dados": c.dados, "erro": c.erro}
        for c in resultado.consultas_executadas
    ]
    return {
        "pergunta": texto,
        "dados": dados,
        "servicosIndisponiveis": resultado.servicos_indisponiveis,
        "hoje": _hoje(),
    }


def _consultas_pedidas(consultas_da_ia) -> list[ConsultaPedida] | None:
    if not isinstance(consultas_da_ia, list) or not all(isinstance(c, dict) for c in consultas_da_ia):
        return None
    return [ConsultaPedida(id=str(c.get("id")), parametros=c.get("parametros") or {}) for c in consultas_da_ia]


def _uso(etapa: str, resposta_do_assistente: dict) -> UsoDaIA:
    return UsoDaIA(
        etapa=etapa,
        provedor=resposta_do_assistente["provedorIa"],
        instancia=resposta_do_assistente["instancia"],
    )


def _resposta(modo: ModoResposta, texto: str, resultado: ResultadoConsultas, uso_da_ia: list[UsoDaIA]) -> Resposta:
    return Resposta(
        modo=modo,
        texto=texto,
        consultas_executadas=resultado.consultas_executadas,
        servicos_indisponiveis=resultado.servicos_indisponiveis,
        sugestoes=[],
        uso_da_ia=uso_da_ia,
    )
