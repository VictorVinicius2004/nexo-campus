# Consultas que o Acadêmico oferece ao Nexo Campus: publicadas no anúncio do serviço (descoberta de serviços).

CATALOGO = [
    {
        "id": "calendario",
        "descricao": "Eventos do calendário acadêmico: semestre, provas, feriados, recesso, matrícula e eventos",
        "parametros": [
            {"nome": "termo", "descricao": "palavras do título ou tipo do evento", "obrigatorio": False},
            {"nome": "desde", "descricao": "data inicial AAAA-MM-DD", "obrigatorio": False},
            {"nome": "ate", "descricao": "data final AAAA-MM-DD", "obrigatorio": False},
        ],
        "documento": """query($termo: String, $desde: String, $ate: String) {
            calendario(termo: $termo, desde: $desde, ate: $ate) { id titulo tipo dataInicio dataFim }
        }""",
    },
    {
        "id": "setores",
        "descricao": "Setores do campus: o que fazem, local, horário de atendimento e contato",
        "parametros": [{"nome": "termo", "descricao": "nome do setor ou assunto atendido", "obrigatorio": False}],
        "documento": """query($termo: String) {
            setores(termo: $termo) { id nome local horarioAtendimento contato descricao }
        }""",
    },
]
