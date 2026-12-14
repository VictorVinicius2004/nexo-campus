# Consultas que a Biblioteca oferece ao Nexo Campus: publicadas no anúncio do serviço (descoberta de serviços).

CATALOGO = [
    {
        "id": "buscarLivros",
        "descricao": "Livros do acervo e quantos exemplares estão disponíveis; o termo filtra por título, autor ou assunto (sem termo, lista todo o acervo)",
        "parametros": [{"nome": "termo", "descricao": "palavras do título, autor ou assunto", "obrigatorio": False}],
        "documento": """query($termo: String) {
            buscarLivros(termo: $termo) { id titulo autor assunto ano totalExemplares disponiveis }
        }""",
    },
    {
        "id": "infoBiblioteca",
        "descricao": "Horários de funcionamento da biblioteca e regras de empréstimo (prazo, limite, multa)",
        "parametros": [],
        "documento": """query {
            infoBiblioteca {
                horarios { diaSemana abertura fechamento } diasFechada
                prazoEmprestimoDias limiteLivros multaPorDia regras
            }
        }""",
    },
]
