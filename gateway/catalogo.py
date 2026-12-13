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
            descricao="Livros do acervo cujo título, autor ou assunto contém o termo, com exemplares disponíveis",
            parametros=[Parametro("termo", "palavras do título, autor ou assunto", obrigatorio=True)],
            documento="""query($termo: String!) {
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


def validar(consultas: list[tuple[str, dict | None]]) -> list[str]:
    erros = []
    if not consultas:
        erros.append("nenhuma consulta informada")
    if len(consultas) > MAX_CONSULTAS:
        erros.append(f"no máximo {MAX_CONSULTAS} consultas por vez")
    for id_, parametros in consultas:
        consulta = CATALOGO.get(id_)
        if consulta is None:
            erros.append(f"consulta '{id_}' não existe no catálogo")
            continue
        parametros = parametros or {}
        permitidos = {p.nome for p in consulta.parametros}
        for nome in parametros.keys() - permitidos:
            erros.append(f"{id_}: parâmetro '{nome}' não existe")
        for p in consulta.parametros:
            if p.obrigatorio and not parametros.get(p.nome):
                erros.append(f"{id_}: parâmetro '{p.nome}' é obrigatório")
        for nome, valor in parametros.items():
            if valor is not None and not isinstance(valor, str):
                erros.append(f"{id_}: parâmetro '{nome}' deve ser texto")
    return erros
