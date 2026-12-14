# Catálogo fechado de consultas (RNF01): a única lista que a IA e o modo cru podem usar.
# As consultas vêm dos anúncios dos setores (registro.py); aqui ficam a estrutura e a validação.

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


@dataclass(frozen=True)
class ConsultaPedida:
    id: str
    parametros: dict


def validar(pedidas: list[ConsultaPedida], catalogo: dict[str, Consulta]) -> list[str]:
    if not pedidas:
        return ["nenhuma consulta informada"]
    if len(pedidas) > MAX_CONSULTAS:
        return [f"no máximo {MAX_CONSULTAS} consultas por vez"]
    return [erro for pedida in pedidas for erro in _erros_da_consulta(pedida, catalogo)]


def _erros_da_consulta(pedida: ConsultaPedida, catalogo: dict[str, Consulta]) -> list[str]:
    consulta = catalogo.get(pedida.id)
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


def descrever_para_ia(catalogo: dict[str, Consulta]) -> list[dict]:
    return [
        {
            "id": c.id,
            "descricao": c.descricao,
            "parametros": [{"nome": p.nome, "descricao": p.descricao, "obrigatorio": p.obrigatorio} for p in c.parametros],
        }
        for c in catalogo.values()
    ]
