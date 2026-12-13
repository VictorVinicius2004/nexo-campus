-- Banco do Acadêmico: executado pelo PostgreSQL só na primeira inicialização (volume vazio).
CREATE EXTENSION IF NOT EXISTS unaccent;

CREATE TABLE eventos (
    id          SERIAL PRIMARY KEY,
    titulo      TEXT NOT NULL,
    tipo        TEXT NOT NULL CHECK (tipo IN ('semestre', 'prova', 'feriado', 'recesso', 'matricula', 'evento')),
    data_inicio DATE NOT NULL,
    data_fim    DATE NOT NULL,
    CHECK (data_fim >= data_inicio)
);

CREATE TABLE setores (
    id                  SERIAL PRIMARY KEY,
    nome                TEXT NOT NULL,
    local               TEXT NOT NULL,
    horario_atendimento TEXT NOT NULL,
    contato             TEXT NOT NULL,
    descricao           TEXT NOT NULL
);

INSERT INTO eventos (titulo, tipo, data_inicio, data_fim) VALUES
('Início do semestre letivo 2026.2', 'semestre', '2026-08-03', '2026-08-03'),
('Ajuste de matrícula 2026.2', 'matricula', '2026-08-03', '2026-08-07'),
('Independência do Brasil', 'feriado', '2026-09-07', '2026-09-07'),
('Primeira semana de provas', 'prova', '2026-09-28', '2026-10-02'),
('Nossa Senhora Aparecida', 'feriado', '2026-10-12', '2026-10-12'),
('Semana Nacional de Ciência e Tecnologia', 'evento', '2026-10-19', '2026-10-23'),
('Finados', 'feriado', '2026-11-02', '2026-11-02'),
('Proclamação da República', 'feriado', '2026-11-15', '2026-11-15'),
('Dia Nacional de Zumbi e da Consciência Negra', 'feriado', '2026-11-20', '2026-11-20'),
('Segunda semana de provas', 'prova', '2026-11-30', '2026-12-04'),
('Apresentação dos trabalhos finais de curso', 'evento', '2026-12-07', '2026-12-11'),
('Exames finais', 'prova', '2026-12-14', '2026-12-16'),
('Prazo final para lançamento de notas', 'semestre', '2026-12-17', '2026-12-17'),
('Fim do semestre letivo 2026.2', 'semestre', '2026-12-18', '2026-12-18'),
('Recesso escolar de fim de ano', 'recesso', '2026-12-21', '2027-01-29'),
('Natal', 'feriado', '2026-12-25', '2026-12-25'),
('Confraternização Universal', 'feriado', '2027-01-01', '2027-01-01'),
('Rematrícula 2027.1', 'matricula', '2027-01-25', '2027-02-05'),
('Carnaval', 'feriado', '2027-02-08', '2027-02-10'),
('Início do semestre letivo 2027.1', 'semestre', '2027-02-22', '2027-02-22');

INSERT INTO setores (nome, local, horario_atendimento, contato, descricao) VALUES
('Secretaria / Registro Escolar', 'Prédio administrativo, térreo, sala 02', 'Segunda a sexta, 07:30 às 21:00', 'secretaria@campus.exemplo.edu.br | (38) 0000-0001',
 'Matrícula, rematrícula, declarações, histórico escolar, trancamento e documentos acadêmicos.'),
('Coordenação do curso de Sistemas de Informação', 'Bloco de informática, sala 105', 'Segunda a sexta, 13:00 às 21:00', 'coord.si@campus.exemplo.edu.br | (38) 0000-0002',
 'Orientação acadêmica, aproveitamento de disciplinas, estágio, TCC e dúvidas sobre a matriz curricular.'),
('Biblioteca', 'Prédio da biblioteca, ao lado do auditório', 'Segunda a quinta, 07:30 às 22:00; sexta até 21:00; sábado, 08:00 às 12:00', 'biblioteca@campus.exemplo.edu.br | (38) 0000-0003',
 'Empréstimo e devolução de livros, salas de estudo, acesso a periódicos e normalização de trabalhos.'),
('Assistência Estudantil', 'Prédio administrativo, 1º andar, sala 110', 'Segunda a sexta, 08:00 às 17:00', 'assistencia@campus.exemplo.edu.br | (38) 0000-0004',
 'Auxílios estudantis, apoio psicológico e pedagógico, alimentação e moradia estudantil.'),
('Coordenação de Tecnologia da Informação', 'Bloco de informática, sala 101', 'Segunda a sexta, 07:30 às 17:00', 'ti@campus.exemplo.edu.br | (38) 0000-0005',
 'Contas de acesso, rede Wi-Fi, e-mail institucional e suporte aos laboratórios de informática.'),
('Protocolo', 'Prédio administrativo, térreo, sala 01', 'Segunda a sexta, 08:00 às 17:00', 'protocolo@campus.exemplo.edu.br | (38) 0000-0006',
 'Abertura e acompanhamento de processos e requerimentos, recebimento de documentos.');
