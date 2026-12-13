# Catálogo fechado de consultas (RNF01): a única lista que a IA e o modo cru podem usar.

from dataclasses import dataclass, field

MAX_CONSULTAS = 3


@dataclass(frozen=True)
class Parametro:
    nome: str
    descricao: str
    obrigatorio: bool = False


@dataclass(frozen=True)
class Consulta:
    id: str
    servico: str
    descricao: str
    documento: str
    parametros: list[Parametro] = field(default_factory=list)


CATALOGO: dict[str, Consulta] = {
    c.id: c
    for c in [
        Consulta(
            id="buscarLivros",
            servico="biblioteca",
            descricao="Livros do acervo e quantos exemplares estão disponíveis; o termo filtra por título, autor ou assunto (sem termo, lista todo o acervo)",
            parametros=[Parametro("termo", "palavras do título, autor ou assunto")],
            documento="""query($termo: String) {
                buscarLivros(termo: $termo) { id titulo autor assunto ano totalExemplares disponiveis }
            }""",
        ),
        Consulta(
            id="infoBiblioteca",
            servico="biblioteca",
            descricao="Horários de funcionamento da biblioteca e regras de empréstimo (prazo, limite, multa)",
            documento="""query {
                infoBiblioteca {
                    horarios { diaSemana abertura fechamento } diasFechada
                    prazoEmprestimoDias limiteLivros multaPorDia regras
                }
            }""",
        ),
        Consulta(
            id="calendario",
            servico="academico",
            descricao="Eventos do calendário acadêmico: semestre, provas, feriados, recesso, matrícula e eventos",
            parametros=[
                Parametro("termo", "palavras do título ou tipo do evento"),
                Parametro("desde", "data inicial AAAA-MM-DD"),
                Parametro("ate", "data final AAAA-MM-DD"),
            ],
            documento="""query($termo: String, $desde: String, $ate: String) {
                calendario(termo: $termo, desde: $desde, ate: $ate) { id titulo tipo dataInicio dataFim }
            }""",
        ),
        Consulta(
            id="setores",
            servico="academico",
            descricao="Setores do campus: o que fazem, local, horário de atendimento e contato",
            parametros=[Parametro("termo", "nome do setor ou assunto atendido")],
            documento="""query($termo: String) {
                setores(termo: $termo) { id nome local horarioAtendimento contato descricao }
            }""",
        ),
    ]
}


@dataclass(frozen=True)
class ConsultaPedida:
    id: str
    parametros: dict


def validar(pedidas: list[ConsultaPedida]) -> list[str]:
    if not pedidas:
        return ["nenhuma consulta informada"]
    if len(pedidas) > MAX_CONSULTAS:
        return [f"no máximo {MAX_CONSULTAS} consultas por vez"]
    return [erro for pedida in pedidas for erro in _erros_da_consulta(pedida)]


def _erros_da_consulta(pedida: ConsultaPedida) -> list[str]:
    consulta = CATALOGO.get(pedida.id)
    if consulta is None:
        return [f"consulta '{pedida.id}' não existe no catálogo"]
    if not isinstance(pedida.parametros, dict):
        return [f"{pedida.id}: os parâmetros devem ser um objeto"]
    permitidos = {p.nome for p in consulta.parametros}
    erros = [f"{pedida.id}: parâmetro '{nome}' não existe" for nome in pedida.parametros.keys() - permitidos]
    erros += [
        f"{pedida.id}: parâmetro '{p.nome}' é obrigatório"
        for p in consulta.parametros
        if p.obrigatorio and not pedida.parametros.get(p.nome)
    ]
    erros += [
        f"{pedida.id}: parâmetro '{nome}' deve ser texto"
        for nome, valor in pedida.parametros.items()
        if valor is not None and not isinstance(valor, str)
    ]
    return erros


def descrever_para_ia() -> list[dict]:
    return [
        {
            "id": c.id,
            "descricao": c.descricao,
            "parametros": [{"nome": p.nome, "descricao": p.descricao, "obrigatorio": p.obrigatorio} for p in c.parametros],
        }
        for c in CATALOGO.values()
    ]
