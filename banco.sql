-- =====================================================================
-- PROJETO FINAL TBDES - UFSCar
-- Sistema de Gestao de Presenca e Projetos - Formula Route UFSCar
-- Script do Banco de Dados (PostgreSQL)
-- =====================================================================

-- Limpa as tabelas caso ja existam (mesmo padrao visto em aula)
DROP TABLE IF EXISTS registro_presenca, turno_oficina, reuniao, alocacao, projeto, membro, pasta CASCADE;

-- 1. Tabela Pasta
CREATE TABLE pasta (
    id_pasta INT PRIMARY KEY,
    nome VARCHAR(100)
);

-- 2. Tabela Membro (gerentes usam o mesmo cadastro de membro)
CREATE TABLE membro (
    ra INT PRIMARY KEY,
    nome VARCHAR(100),
    cargo VARCHAR(50),
    id_pasta INT,
    FOREIGN KEY (id_pasta) REFERENCES pasta(id_pasta)
);

-- 3. Tabela Projeto
CREATE TABLE projeto (
    id_projeto INT PRIMARY KEY,
    nome VARCHAR(100),
    descricao VARCHAR(200)
);

-- 4. Tabela Alocacao (Relacionamento N:N entre Membro e Projeto)
CREATE TABLE alocacao (
    ra_membro INT,
    id_projeto INT,
    PRIMARY KEY (ra_membro, id_projeto),
    FOREIGN KEY (ra_membro) REFERENCES membro(ra),
    FOREIGN KEY (id_projeto) REFERENCES projeto(id_projeto)
);

-- 5. Tabela Reuniao (id_pasta fica NULL quando for reuniao GERAL)
CREATE TABLE reuniao (
    id_reuniao INT PRIMARY KEY,
    titulo VARCHAR(100),
    tipo VARCHAR(20),
    data_reuniao DATE,
    id_pasta INT,
    FOREIGN KEY (id_pasta) REFERENCES pasta(id_pasta)
);

-- 6. Tabela Turno de Oficina (cada turno tem um membro gerente escalado)
CREATE TABLE turno_oficina (
    id_turno INT PRIMARY KEY,
    data_turno DATE,
    horario VARCHAR(30),
    ra_gerente_escalado INT,
    FOREIGN KEY (ra_gerente_escalado) REFERENCES membro(ra)
);

-- 7. Tabela Registro de Presenca
-- Liga quem participou (ra_membro), quem fez a chamada (ra_gerente)
-- e a atividade (id_reuniao OU id_turno)
CREATE TABLE registro_presenca (
    id_presenca INT PRIMARY KEY,
    ra_membro INT,
    ra_gerente INT,
    id_reuniao INT,
    id_turno INT,
    FOREIGN KEY (ra_membro) REFERENCES membro(ra),
    FOREIGN KEY (ra_gerente) REFERENCES membro(ra),
    FOREIGN KEY (id_reuniao) REFERENCES reuniao(id_reuniao),
    FOREIGN KEY (id_turno) REFERENCES turno_oficina(id_turno)
);

-- =====================================================================
-- POPULANDO O BANCO PARA TESTES (DML)
-- =====================================================================

INSERT INTO pasta VALUES
    (1, 'Eletronica'),
    (2, 'Aerodinamica'),
    (3, 'RH');

INSERT INTO membro VALUES
    (101, 'Ana', 'Gerente de Pasta', 1),
    (102, 'Bruno', 'Membro', 1),
    (103, 'Carlos', 'Gerente de RH', 3),
    (104, 'Diana', 'Gerente de Pasta', 2),
    (105, 'Eduardo', 'Membro', NULL);

INSERT INTO projeto VALUES
    (1, 'Telemetria', 'Sistema de aquisicao de dados do carro'),
    (2, 'Asa Dianteira', 'Projeto aerodinamico da asa dianteira');

INSERT INTO alocacao VALUES
    (101, 1),
    (102, 1),
    (104, 2);

INSERT INTO reuniao VALUES
    (1, 'Reuniao Semanal Eletronica', 'PASTA', '2026-11-23', 1),
    (2, 'Reuniao Geral da Equipe', 'GERAL', '2026-11-24', NULL);

INSERT INTO turno_oficina VALUES
    (1, '2026-11-25', '14:00 - 16:00', 101),
    (2, '2026-11-26', '08:00 - 10:00', 104);

-- Presencas registradas:
-- 1 e 2: Reuniao da pasta de Eletronica (chamada feita pela Ana - RA 101)
-- 3 e 4: Reuniao Geral (chamada feita pelo Carlos do RH - RA 103)
-- 5: Check no turno 1 da oficina para o Bruno (marcado pela Ana - RA 101)
INSERT INTO registro_presenca VALUES
    (1, 101, 101, 1, NULL),
    (2, 102, 101, 1, NULL),
    (3, 102, 103, 2, NULL),
    (4, 104, 103, 2, NULL),
    (5, 102, 101, NULL, 1);

-- =====================================================================
-- CONSULTAS BASICAS DE TESTE (SELECT E JOIN VISTOS EM AULA)
-- =====================================================================

-- 1. Listar todos os membros e suas pastas (incluindo quem ainda nao tem pasta)
SELECT m.ra, m.nome AS membro, m.cargo, p.nome AS pasta
FROM membro AS m
LEFT JOIN pasta AS p ON m.id_pasta = p.id_pasta;

-- 2. Listar os membros alocados em cada projeto
SELECT m.nome AS membro, pr.nome AS projeto
FROM alocacao AS a
INNER JOIN membro AS m ON a.ra_membro = m.ra
INNER JOIN projeto AS pr ON a.id_projeto = pr.id_projeto;

-- 3. Consultar presencas nas reunioes (mostrando participante e gerente que fez a chamada)
SELECT r.titulo, r.tipo, participante.nome AS quem_participou, gerente.nome AS quem_chamou
FROM registro_presenca AS rp
INNER JOIN reuniao AS r ON rp.id_reuniao = r.id_reuniao
INNER JOIN membro AS participante ON rp.ra_membro = participante.ra
INNER JOIN membro AS gerente ON rp.ra_gerente = gerente.ra;

-- 4. Consultar checks de oficina e horas cumpridas (cada check = 2 horas)
SELECT participante.ra, participante.nome AS membro, COUNT(rp.id_turno) AS checks_oficina,
       (COUNT(rp.id_turno) * 2) AS horas_cumpridas
FROM membro AS participante
LEFT JOIN registro_presenca AS rp ON participante.ra = rp.ra_membro AND rp.id_turno IS NOT NULL
GROUP BY participante.ra, participante.nome
ORDER BY participante.ra ASC;
