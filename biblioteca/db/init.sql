-- Banco da Biblioteca: executado pelo PostgreSQL só na primeira inicialização (volume vazio).
CREATE EXTENSION IF NOT EXISTS unaccent;

CREATE TABLE livros (
    id               SERIAL PRIMARY KEY,
    titulo           TEXT    NOT NULL,
    autor            TEXT    NOT NULL,
    assunto          TEXT    NOT NULL,
    ano              INTEGER NOT NULL,
    total_exemplares INTEGER NOT NULL CHECK (total_exemplares >= 0),
    disponiveis      INTEGER NOT NULL,
    CHECK (disponiveis BETWEEN 0 AND total_exemplares)
);

CREATE TABLE horarios (
    dia_semana  INTEGER PRIMARY KEY CHECK (dia_semana BETWEEN 0 AND 6), -- 0 = domingo
    abertura    TIME NOT NULL,
    fechamento  TIME NOT NULL
);

CREATE TABLE politica (
    id                    INTEGER PRIMARY KEY CHECK (id = 1),
    prazo_emprestimo_dias INTEGER       NOT NULL,
    limite_livros         INTEGER       NOT NULL,
    multa_por_dia         NUMERIC(6, 2) NOT NULL,
    observacoes           TEXT          NOT NULL
);

CREATE TABLE movimentacoes (
    id        SERIAL PRIMARY KEY,
    livro_id  INTEGER     NOT NULL REFERENCES livros (id),
    tipo      TEXT        NOT NULL CHECK (tipo IN ('emprestimo', 'devolucao')),
    data_hora TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO livros (titulo, autor, assunto, ano, total_exemplares, disponiveis) VALUES
('Sistemas Distribuídos: Princípios e Paradigmas', 'Andrew S. Tanenbaum; Maarten van Steen', 'sistemas distribuídos', 2007, 4, 1),
('Sistemas Distribuídos: Conceitos e Projeto', 'George Coulouris; Jean Dollimore; Tim Kindberg', 'sistemas distribuídos', 2013, 3, 0),
('Designing Data-Intensive Applications', 'Martin Kleppmann', 'sistemas distribuídos; banco de dados', 2017, 2, 2),
('Redes de Computadores e a Internet', 'James F. Kurose; Keith W. Ross', 'redes de computadores', 2021, 5, 3),
('Redes de Computadores', 'Andrew S. Tanenbaum; David Wetherall', 'redes de computadores', 2011, 3, 2),
('Sistemas Operacionais Modernos', 'Andrew S. Tanenbaum; Herbert Bos', 'sistemas operacionais', 2016, 4, 0),
('Fundamentos de Sistemas Operacionais', 'Abraham Silberschatz; Peter B. Galvin; Greg Gagne', 'sistemas operacionais', 2015, 3, 3),
('Sistema de Banco de Dados', 'Abraham Silberschatz; Henry F. Korth; S. Sudarshan', 'banco de dados', 2020, 4, 2),
('Sistemas de Banco de Dados', 'Ramez Elmasri; Shamkant B. Navathe', 'banco de dados', 2018, 3, 1),
('Engenharia de Software', 'Ian Sommerville', 'engenharia de software', 2019, 5, 4),
('Engenharia de Software: Uma Abordagem Profissional', 'Roger S. Pressman; Bruce R. Maxim', 'engenharia de software', 2021, 3, 0),
('Código Limpo', 'Robert C. Martin', 'engenharia de software; programação', 2009, 4, 2),
('Arquitetura Limpa', 'Robert C. Martin', 'arquitetura de software', 2019, 2, 1),
('Padrões de Projeto', 'Erich Gamma; Richard Helm; Ralph Johnson; John Vlissides', 'arquitetura de software; programação', 2000, 3, 3),
('Construindo Microsserviços', 'Sam Newman', 'arquitetura de software; microsserviços', 2022, 2, 0),
('Algoritmos: Teoria e Prática', 'Thomas H. Cormen; Charles E. Leiserson; Ronald L. Rivest; Clifford Stein', 'algoritmos', 2012, 5, 2),
('Estruturas de Dados e Algoritmos em Java', 'Michael T. Goodrich; Roberto Tamassia', 'estruturas de dados; algoritmos', 2013, 3, 3),
('Python Fluente', 'Luciano Ramalho', 'programação; python', 2023, 3, 1),
('Pense em Python', 'Allen B. Downey', 'programação; python', 2016, 4, 4),
('Inteligência Artificial: Uma Abordagem Moderna', 'Stuart Russell; Peter Norvig', 'inteligência artificial', 2022, 3, 1),
('Mãos à Obra: Aprendizado de Máquina com Scikit-Learn, Keras e TensorFlow', 'Aurélien Géron', 'inteligência artificial; aprendizado de máquina', 2021, 2, 2),
('Organização e Projeto de Computadores', 'David A. Patterson; John L. Hennessy', 'arquitetura de computadores', 2017, 3, 2),
('Compiladores: Princípios, Técnicas e Ferramentas', 'Alfred V. Aho; Monica S. Lam; Ravi Sethi; Jeffrey D. Ullman', 'compiladores', 2008, 2, 2),
('Segurança de Computadores: Princípios e Práticas', 'William Stallings; Lawrie Brown', 'segurança da informação', 2014, 2, 1),
('Matemática Discreta e suas Aplicações', 'Kenneth H. Rosen', 'matemática discreta', 2019, 4, 3);

INSERT INTO horarios (dia_semana, abertura, fechamento) VALUES
(1, '07:30', '22:00'),
(2, '07:30', '22:00'),
(3, '07:30', '22:00'),
(4, '07:30', '22:00'),
(5, '07:30', '21:00'),
(6, '08:00', '12:00');

INSERT INTO politica (id, prazo_emprestimo_dias, limite_livros, multa_por_dia, observacoes) VALUES
(1, 14, 3, 1.00,
 'Empréstimo mediante apresentação da carteirinha estudantil. Renovação online uma vez, se não houver reserva. '
 'Obras de referência e livros com apenas um exemplar são de consulta local. Em períodos de recesso o horário pode mudar.');
