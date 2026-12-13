# Tipos do schema GraphQL público do Gateway.

from enum import Enum

import strawberry
from strawberry.scalars import JSON


@strawberry.type
class Parametro:
    nome: str
    descricao: str
    obrigatorio: bool


@strawberry.type
class ConsultaDisponivel:
    id: str
    servico: str
    descricao: str
    parametros: list[Parametro]


@strawberry.input
class ConsultaEntrada:
    id: str
    parametros: JSON | None = None


@strawberry.type
class ConsultaExecutada:
    id: str
    servico: str
    parametros: JSON | None
    origem: str
    servico_disponivel: bool
    ok: bool
    dados: JSON | None
    erro: str | None


@strawberry.type
class ResultadoConsultas:
    consultas_executadas: list[ConsultaExecutada]
    servicos_indisponiveis: list[str]


@strawberry.enum
class ModoResposta(Enum):
    IA = "IA"
    DADOS_CRUS = "DADOS_CRUS"
    ESCOLHA_MANUAL = "ESCOLHA_MANUAL"


@strawberry.type
class UsoDaIA:
    etapa: str
    provedor: str
    instancia: str


@strawberry.type
class Resposta:
    modo: ModoResposta
    texto: str | None
    consultas_executadas: list[ConsultaExecutada]
    servicos_indisponiveis: list[str]
    sugestoes: list[ConsultaDisponivel]
    uso_da_ia: list[UsoDaIA]
