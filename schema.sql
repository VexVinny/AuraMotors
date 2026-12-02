-- =============================================================================
-- AURA MOTORS - ESQUEMA RELACIONAL NORMALIZADO (1NF -> 2NF -> 3NF -> BCNF -> 4NF)
-- Baseado em:
--   - Minimundo Aura Motors (Concessionária e Catálogo de Veículos)
--   - Cap. 6 (Silberschatz): Modelo E-R, Redução Relacional, Especialização,
--     Atributos Compostos e Multivalorados
--   - Cap. 7 (Silberschatz): Normalização (1NF, 2NF, 3NF, BCNF, 4NF),
--     Decomposição Sem Perdas, Preservação de Dependências e Dados Temporais
--   - Cap. 8 (Silberschatz): Tipos Complexos (JSONB, Arrays, XML, UDTs,
--     Herança de Tabelas, Busca Textual com Ranking e Dados Espaciais)
-- =============================================================================

DROP SCHEMA IF EXISTS aura_motors CASCADE;
CREATE SCHEMA aura_motors;

-- =============================================================================
-- 1. TIPOS DEFINIDOS PELO USUÁRIO (Cap. 8 - Object-Relational / UDTs)
-- =============================================================================

-- Domínio controlado para o status de cada veículo no pátio
CREATE TYPE aura_motors.status_veiculo AS ENUM (
    'Disponível',
    'Reservado',
    'Vendido',
    'Manutenção'
);

-- Tipo composto para endereço (Cap. 6 atributo composto + Cap. 8 UDT composto)
CREATE TYPE aura_motors.endereco_composto AS (
    logradouro VARCHAR(120),
    numero     VARCHAR(20),
    bairro     VARCHAR(60),
    cidade     VARCHAR(60),
    estado     CHAR(2),
    cep        VARCHAR(10)
);

-- =============================================================================
-- 2. CATÁLOGO NORMALIZADO DE VEÍCULOS (BCNF + 4NF + Minimundo + Cap. 8)
-- =============================================================================
-- Eliminação de dependências transitivas do esquema antigo:
--   Antes: veiculo(id_veiculo, modelo, ..., id_montadora, id_marca, id_categoria)
--          Violava 3NF/BCNF pois: id_marca -> id_montadora e modelo -> id_marca, id_categoria
--   Depois:
--     montadora(id_montadora, nome_montadora, pais_origem)
--     marca(id_marca, nome_marca, id_montadora)
--     categoria(id_categoria, nome_categoria)
--     modelo_veiculo(id_modelo, nome_modelo, id_marca, id_categoria)
--     veiculo(id_veiculo, id_modelo, id_filial, ano_fabricacao, cor, motorizacao,
--             quilometragem, preco, status, especificacoes_extras, tags, ...)

CREATE TABLE aura_motors.montadora (
    id_montadora   SERIAL PRIMARY KEY,
    nome_montadora VARCHAR(100) NOT NULL UNIQUE,
    pais_origem    VARCHAR(60)  NOT NULL DEFAULT 'Não informado'
);

CREATE TABLE aura_motors.marca (
    id_marca     SERIAL PRIMARY KEY,
    nome_marca   VARCHAR(100) NOT NULL UNIQUE,
    id_montadora INT          NOT NULL REFERENCES aura_motors.montadora(id_montadora)
);

CREATE TABLE aura_motors.categoria (
    id_categoria   SERIAL PRIMARY KEY,
    nome_categoria VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE aura_motors.modelo_veiculo (
    id_modelo    SERIAL PRIMARY KEY,
    nome_modelo  VARCHAR(100) NOT NULL,
    id_marca     INT          NOT NULL REFERENCES aura_motors.marca(id_marca),
    id_categoria INT          NOT NULL REFERENCES aura_motors.categoria(id_categoria),
    UNIQUE (nome_modelo, id_marca)
);

-- Filiais da concessionária com UDT composto (endereco) e dados espaciais (Cap. 8)
-- Convenção do POINT: (latitude, longitude)
CREATE TABLE aura_motors.filial (
    id_filial      SERIAL PRIMARY KEY,
    nome_filial    VARCHAR(100)                  NOT NULL UNIQUE,
    endereco       aura_motors.endereco_composto NOT NULL,
    localizacao    POINT                         NOT NULL,
    area_cobertura CIRCLE                        NOT NULL
);

CREATE TABLE aura_motors.veiculo (
    id_veiculo            SERIAL PRIMARY KEY,
    id_modelo             INT                        NOT NULL REFERENCES aura_motors.modelo_veiculo(id_modelo),
    id_filial             INT                        NOT NULL REFERENCES aura_motors.filial(id_filial),
    ano_fabricacao        INT                        NOT NULL CHECK (ano_fabricacao >= 1886 AND ano_fabricacao <= 2100),
    cor                   VARCHAR(40)                NOT NULL,
    motorizacao           VARCHAR(50)                NOT NULL,
    quilometragem         INT                        NOT NULL DEFAULT 0 CHECK (quilometragem >= 0),
    preco                 NUMERIC(12,2)              NOT NULL CHECK (preco > 0),
    status                aura_motors.status_veiculo NOT NULL DEFAULT 'Disponível',
    -- Cap. 8: Semi-estruturado (JSONB) para ficha técnica flexível (potência, câmbio, combustível, bateria, etc.)
    especificacoes_extras JSONB                      NOT NULL DEFAULT '{}'::jsonb,
    -- Cap. 8: Array para selos/etiquetas de destaque do veículo
    tags                  TEXT[]                     NOT NULL DEFAULT '{}',
    -- Cap. 8: Texto livre para busca textual (Information Retrieval) com ranking
    descricao_anuncio     TEXT                       NOT NULL DEFAULT '',
    busca_texto           TSVECTOR GENERATED ALWAYS AS (
        to_tsvector(
            'portuguese',
            coalesce(cor, '') || ' ' ||
            coalesce(motorizacao, '') || ' ' ||
            coalesce(descricao_anuncio, '')
        )
    ) STORED
);

-- 4NF / N:N: Opcionais separados em tabela própria (sem listas CSV e sem misturar MVDs)
CREATE TABLE aura_motors.opcional (
    id_opcional   SERIAL PRIMARY KEY,
    nome_opcional VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE aura_motors.veiculo_opcional (
    id_veiculo  INT NOT NULL REFERENCES aura_motors.veiculo(id_veiculo) ON DELETE CASCADE,
    id_opcional INT NOT NULL REFERENCES aura_motors.opcional(id_opcional),
    PRIMARY KEY (id_veiculo, id_opcional)
);

-- =============================================================================
-- 3. DADOS TEMPORAIS (Cap. 7 - Modeling Temporal Data)
-- =============================================================================
-- Registra o intervalo de validade [valido_de, valido_ate) de cada preço de veículo.
-- valido_ate IS NULL indica o preço vigente no momento atual.

CREATE TABLE aura_motors.historico_preco_veiculo (
    id_historico SERIAL PRIMARY KEY,
    id_veiculo   INT           NOT NULL REFERENCES aura_motors.veiculo(id_veiculo) ON DELETE CASCADE,
    preco        NUMERIC(12,2) NOT NULL CHECK (preco > 0),
    valido_de    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    valido_ate   TIMESTAMP     NULL,
    CHECK (valido_ate IS NULL OR valido_ate > valido_de)
);

-- =============================================================================
-- 4. PESSOAS: GENERALIZAÇÃO / ESPECIALIZAÇÃO + MULTIVALORADO (Cap. 6 + 1NF/3NF/4NF)
-- =============================================================================
-- Método 1 do Cap. 6:
--   Superclasse: pessoa(id_pessoa, nome, cpf, data_cadastro)
--   Subclasses (especialização sobreposta - um colaborador pode ser cliente):
--     cliente(id_cliente -> pessoa.id_pessoa, email)
--     colaborador(id_colaborador -> pessoa.id_pessoa, id_cargo -> cargo.id_cargo)
--   Atributo multivalorado (1NF/4NF):
--     pessoa_telefone(id_pessoa, telefone, tipo)

CREATE TABLE aura_motors.pessoa (
    id_pessoa     SERIAL PRIMARY KEY,
    nome          VARCHAR(100) NOT NULL,
    cpf           VARCHAR(14)  NOT NULL UNIQUE,
    data_cadastro DATE         NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE aura_motors.pessoa_telefone (
    id_pessoa INT         NOT NULL REFERENCES aura_motors.pessoa(id_pessoa) ON DELETE CASCADE,
    telefone  VARCHAR(20) NOT NULL,
    tipo      VARCHAR(20) NOT NULL DEFAULT 'Celular',
    PRIMARY KEY (id_pessoa, telefone)
);

CREATE TABLE aura_motors.cargo (
    id_cargo            SERIAL PRIMARY KEY,
    nome_cargo          VARCHAR(50)  NOT NULL UNIQUE,
    comissao_percentual NUMERIC(5,2) NOT NULL DEFAULT 2.00
                        CHECK (comissao_percentual >= 0 AND comissao_percentual <= 100)
);

CREATE TABLE aura_motors.cliente (
    id_cliente INT          PRIMARY KEY REFERENCES aura_motors.pessoa(id_pessoa) ON DELETE CASCADE,
    email      VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE aura_motors.colaborador (
    id_colaborador INT PRIMARY KEY REFERENCES aura_motors.pessoa(id_pessoa) ON DELETE CASCADE,
    id_cargo       INT NOT NULL REFERENCES aura_motors.cargo(id_cargo)
);

-- =============================================================================
-- 5. VENDAS E ITENS DE VENDA (BCNF + Integridade + Desnormalização Controlada)
-- =============================================================================

CREATE TABLE aura_motors.venda (
    id_venda       SERIAL PRIMARY KEY,
    data_venda     DATE          NOT NULL DEFAULT CURRENT_DATE,
    -- Atributo derivado (Cap. 6) mantido como desnormalização controlada (Cap. 7) via trigger
    valor_total    NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_total >= 0),
    id_cliente     INT           NOT NULL REFERENCES aura_motors.cliente(id_cliente),
    id_colaborador INT           NOT NULL REFERENCES aura_motors.colaborador(id_colaborador)
);

CREATE TABLE aura_motors.item_venda (
    id_item         SERIAL PRIMARY KEY,
    id_venda        INT           NOT NULL REFERENCES aura_motors.venda(id_venda) ON DELETE CASCADE,
    -- UNIQUE garante no próprio SGBD que um mesmo veículo físico não seja vendido duas vezes
    id_veiculo      INT           NOT NULL UNIQUE REFERENCES aura_motors.veiculo(id_veiculo),
    preco_praticado NUMERIC(12,2) NOT NULL CHECK (preco_praticado > 0)
);

-- =============================================================================
-- 6. HERANÇA DE TABELAS NATIVA DO POSTGRESQL (Cap. 8 - Table Inheritance)
-- =============================================================================
-- Tabela pai: evento_veiculo
-- Tabelas filhas: evento_manutencao e evento_test_drive (INHERITS)
-- Consultar evento_veiculo retorna polimorficamente todos os eventos do veículo.

CREATE TABLE aura_motors.evento_veiculo (
    id_evento   SERIAL PRIMARY KEY,
    id_veiculo  INT       NOT NULL REFERENCES aura_motors.veiculo(id_veiculo) ON DELETE CASCADE,
    data_evento TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    descricao   TEXT      NOT NULL
);

CREATE TABLE aura_motors.evento_manutencao (
    oficina      VARCHAR(100)  NOT NULL,
    tipo_servico VARCHAR(60)   NOT NULL,
    custo        NUMERIC(10,2) NOT NULL DEFAULT 0.00 CHECK (custo >= 0)
) INHERITS (aura_motors.evento_veiculo);

CREATE TABLE aura_motors.evento_test_drive (
    id_cliente      INT NOT NULL REFERENCES aura_motors.cliente(id_cliente),
    id_colaborador  INT NOT NULL REFERENCES aura_motors.colaborador(id_colaborador),
    duracao_minutos INT NOT NULL CHECK (duracao_minutos > 0),
    avaliacao       INT NULL CHECK (avaliacao BETWEEN 1 AND 5)
) INHERITS (aura_motors.evento_veiculo);

-- =============================================================================
-- 7. FUNÇÕES E TRIGGERS DE CONSISTÊNCIA
-- =============================================================================

-- 7.1 Sincroniza automaticamente o atributo derivado venda.valor_total
CREATE OR REPLACE FUNCTION aura_motors.fn_sincronizar_valor_total_venda()
RETURNS TRIGGER AS $$
DECLARE
    v_id_venda INT;
BEGIN
    v_id_venda := COALESCE(NEW.id_venda, OLD.id_venda);

    UPDATE aura_motors.venda
    SET valor_total = (
        SELECT COALESCE(SUM(preco_praticado), 0.00)
        FROM aura_motors.item_venda
        WHERE id_venda = v_id_venda
    )
    WHERE id_venda = v_id_venda;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_sincronizar_valor_total_venda
AFTER INSERT OR UPDATE OR DELETE ON aura_motors.item_venda
FOR EACH ROW
EXECUTE FUNCTION aura_motors.fn_sincronizar_valor_total_venda();

-- 7.2 Mantém automaticamente a linha do tempo temporal de preços (Cap. 7)
CREATE OR REPLACE FUNCTION aura_motors.fn_registrar_historico_preco()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO aura_motors.historico_preco_veiculo (id_veiculo, preco, valido_de, valido_ate)
        VALUES (NEW.id_veiculo, NEW.preco, CURRENT_TIMESTAMP, NULL);
    ELSIF TG_OP = 'UPDATE' AND NEW.preco IS DISTINCT FROM OLD.preco THEN
        UPDATE aura_motors.historico_preco_veiculo
        SET valido_ate = CURRENT_TIMESTAMP
        WHERE id_veiculo = NEW.id_veiculo
          AND valido_ate IS NULL;

        INSERT INTO aura_motors.historico_preco_veiculo (id_veiculo, preco, valido_de, valido_ate)
        VALUES (NEW.id_veiculo, NEW.preco, CURRENT_TIMESTAMP, NULL);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_registrar_historico_preco
AFTER INSERT OR UPDATE OF preco ON aura_motors.veiculo
FOR EACH ROW
EXECUTE FUNCTION aura_motors.fn_registrar_historico_preco();

-- =============================================================================
-- 8. ÍNDICES ESPECIALIZADOS (Cap. 8: GIN para JSONB/Array/FTS e GiST Espacial)
-- =============================================================================

CREATE INDEX idx_veiculo_especificacoes_gin ON aura_motors.veiculo USING GIN (especificacoes_extras);
CREATE INDEX idx_veiculo_tags_gin           ON aura_motors.veiculo USING GIN (tags);
CREATE INDEX idx_veiculo_busca_texto_gin    ON aura_motors.veiculo USING GIN (busca_texto);
CREATE INDEX idx_filial_localizacao_gist    ON aura_motors.filial  USING GIST (localizacao);
CREATE INDEX idx_filial_cobertura_gist      ON aura_motors.filial  USING GIST (area_cobertura);
CREATE INDEX idx_historico_preco_veiculo    ON aura_motors.historico_preco_veiculo (id_veiculo, valido_de);

-- =============================================================================
-- 9. VIEWS (Reconstrução via Junção Sem Perdas - Cap. 7)
-- =============================================================================

CREATE OR REPLACE VIEW aura_motors.vw_catalogo_veiculos AS
SELECT
    v.id_veiculo,
    mv.nome_modelo AS modelo,
    m.nome_marca AS marca,
    mt.nome_montadora AS montadora,
    c.nome_categoria AS categoria,
    v.ano_fabricacao,
    v.cor,
    v.motorizacao,
    v.quilometragem,
    v.preco,
    v.status::text AS status,
    f.nome_filial AS filial,
    (f.endereco).cidade AS cidade_filial,
    (f.endereco).estado AS estado_filial,
    v.especificacoes_extras,
    v.tags,
    v.descricao_anuncio,
    COALESCE(
        STRING_AGG(o.nome_opcional, ', ' ORDER BY o.nome_opcional),
        'Sem opcionais'
    ) AS opcionais
FROM aura_motors.veiculo v
JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
JOIN aura_motors.montadora mt      ON m.id_montadora = mt.id_montadora
JOIN aura_motors.categoria c       ON mv.id_categoria = c.id_categoria
JOIN aura_motors.filial f          ON v.id_filial = f.id_filial
LEFT JOIN aura_motors.veiculo_opcional vo ON v.id_veiculo = vo.id_veiculo
LEFT JOIN aura_motors.opcional o          ON vo.id_opcional = o.id_opcional
GROUP BY
    v.id_veiculo, mv.nome_modelo, m.nome_marca, mt.nome_montadora,
    c.nome_categoria, f.nome_filial, f.endereco;

CREATE OR REPLACE VIEW aura_motors.vw_desempenho_vendas AS
SELECT
    col.id_colaborador,
    p.nome AS nome_colaborador,
    cg.nome_cargo AS cargo,
    cg.comissao_percentual,
    COUNT(vd.id_venda) AS total_vendas,
    COALESCE(SUM(vd.valor_total), 0.00) AS faturamento_total,
    ROUND(COALESCE(SUM(vd.valor_total), 0.00) * (cg.comissao_percentual / 100.0), 2) AS comissao_acumulada
FROM aura_motors.colaborador col
JOIN aura_motors.pessoa p     ON col.id_colaborador = p.id_pessoa
JOIN aura_motors.cargo cg     ON col.id_cargo = cg.id_cargo
LEFT JOIN aura_motors.venda vd ON col.id_colaborador = vd.id_colaborador
GROUP BY col.id_colaborador, p.nome, cg.nome_cargo, cg.comissao_percentual;

-- =============================================================================
-- 10. POVOAMENTO INICIAL (DML) COMPATÍVEL COM O MINIMUNDO AURA MOTORS
-- =============================================================================

INSERT INTO aura_motors.montadora (nome_montadora, pais_origem) VALUES
('Grupo Volkswagen', 'Alemanha'),
('Toyota Motor Corporation', 'Japão'),
('Stellantis', 'Países Baixos');

INSERT INTO aura_motors.marca (nome_marca, id_montadora) VALUES
('Volkswagen', 1),
('Audi', 1),
('Toyota', 2),
('Jeep', 3);

INSERT INTO aura_motors.categoria (nome_categoria) VALUES
('Sedan'),
('SUV'),
('Hatch'),
('Picape');

INSERT INTO aura_motors.modelo_veiculo (nome_modelo, id_marca, id_categoria) VALUES
('Jetta GLI', 1, 1),
('Polo GTS', 1, 3),
('A3 Sedan S-Line', 2, 1),
('Corolla Cross XRX Hybrid', 3, 2),
('Hilux SRX Plus', 3, 4),
('Compass Longitude T270', 4, 2);

-- Filiais em Palmas-TO, Araguaína-TO e Goiânia-GO
-- CIRCLE(POINT(lat, lon), raio_graus): 1 grau ≈ 111 km
INSERT INTO aura_motors.filial (nome_filial, endereco, localizacao, area_cobertura) VALUES
(
    'Aura Motors Palmas Matriz',
    ROW('Av. Juscelino Kubitschek', '1250', 'Plano Diretor Sul', 'Palmas', 'TO', '77015-000')::aura_motors.endereco_composto,
    POINT(-10.1840, -48.3336),
    CIRCLE(POINT(-10.1840, -48.3336), 1.5)
),
(
    'Aura Motors Araguaína Norte',
    ROW('Av. Filadélfia', '890', 'Setor Oeste', 'Araguaína', 'TO', '77816-540')::aura_motors.endereco_composto,
    POINT(-7.1911, -48.2072),
    CIRCLE(POINT(-7.1911, -48.2072), 1.2)
),
(
    'Aura Motors Goiânia Premium',
    ROW('Av. Jamel Cecílio', '3400', 'Jardim Goiás', 'Goiânia', 'GO', '74810-100')::aura_motors.endereco_composto,
    POINT(-16.7056, -49.2392),
    CIRCLE(POINT(-16.7056, -49.2392), 1.8)
);

INSERT INTO aura_motors.veiculo (
    id_modelo, id_filial, ano_fabricacao, cor, motorizacao, quilometragem,
    preco, status, especificacoes_extras, tags, descricao_anuncio
) VALUES
(
    1, 1, 2024, 'Branco Puro', '2.0 TSI Turbo', 1200, 225000.00, 'Vendido',
    '{"potencia_cv": 231, "cambio": "DSG 7 marchas", "combustivel": "Gasolina", "portas": 4, "tracao": "Dianteira"}'::jsonb,
    ARRAY['unico_dono', 'revisao_concessionaria', 'garantia_fabrica'],
    'Sedan esportivo turbo com acabamento premium, bancos em couro, painel digital e teto solar panorâmico.'
),
(
    1, 1, 2025, 'Cinza Puro', '2.0 TSI Turbo', 0, 249900.00, 'Disponível',
    '{"potencia_cv": 231, "cambio": "DSG 7 marchas", "combustivel": "Gasolina", "portas": 4, "tracao": "Dianteira"}'::jsonb,
    ARRAY['zero_km', 'garantia_fabrica', 'pronta_entrega'],
    'Sedan esportivo zero quilômetro pronto para entrega imediata com controle de cruzeiro adaptativo e som Beats.'
),
(
    2, 2, 2024, 'Vermelho Sunset', '1.4 TSI Turbo Flex', 8500, 148000.00, 'Disponível',
    '{"potencia_cv": 150, "cambio": "Automático 6 marchas", "combustivel": "Flex", "portas": 4, "tracao": "Dianteira"}'::jsonb,
    ARRAY['unico_dono', 'ipva_pago', 'revisao_concessionaria'],
    'Hatch esportivo ágil na cidade e estrada, faróis Matrix LED, multimídia VW Play e baixa quilometragem.'
),
(
    3, 3, 2024, 'Preto Mito', '2.0 TFSI Mild-Hybrid', 4200, 279000.00, 'Disponível',
    '{"potencia_cv": 204, "cambio": "S-Tronic 7 marchas", "combustivel": "Híbrido Leve", "portas": 4, "tracao": "Dianteira"}'::jsonb,
    ARRAY['unico_dono', 'garantia_fabrica', 'blindagem_opcional'],
    'Sedan executivo híbrido leve de luxo com cockpit virtual, bancos esportivos em couro e assistência de faixa.'
),
(
    4, 1, 2025, 'Prata Lua Nova', '1.8 Flex Hybrid', 0, 212000.00, 'Disponível',
    '{"potencia_cv": 122, "cambio": "CVT", "combustivel": "Híbrido Flex", "portas": 4, "tracao": "Dianteira", "consumo_urbano_kml": 17.8}'::jsonb,
    ARRAY['zero_km', 'economico', 'hibrido', 'garantia_fabrica'],
    'SUV híbrido extremamente econômico, silencioso no trânsito urbano, teto solar, pacote Toyota Safety Sense e porta-malas amplo.'
),
(
    5, 2, 2024, 'Branco Pérola', '2.8 Turbodiesel 4x4', 18500, 319000.00, 'Disponível',
    '{"potencia_cv": 204, "cambio": "Automático 6 marchas", "combustivel": "Diesel", "portas": 4, "tracao": "4x4", "capacidade_carga_kg": 1000}'::jsonb,
    ARRAY['unico_dono', 'revisao_concessionaria', '4x4'],
    'Picape robusta turbodiesel 4x4 com suspensão alargada, câmera 360 graus, ideal para estrada e fazenda.'
),
(
    6, 3, 2023, 'Azul Jazz', '1.3 T270 Turbo Flex', 27400, 169500.00, 'Manutenção',
    '{"potencia_cv": 185, "cambio": "Automático 6 marchas", "combustivel": "Flex", "portas": 4, "tracao": "Dianteira"}'::jsonb,
    ARRAY['ipva_pago', 'revisao_concessionaria'],
    'SUV médio confortável com multimídia de 10 polegadas, bancos em couro, alerta de ponto cego e revisão programada.'
);

INSERT INTO aura_motors.opcional (nome_opcional) VALUES
('Teto Solar Panorâmico'),
('Bancos em Couro'),
('Piloto Automático Adaptativo (ACC)'),
('Câmera 360 Graus'),
('Faróis Full LED'),
('Carregador por Indução');

INSERT INTO aura_motors.veiculo_opcional (id_veiculo, id_opcional) VALUES
(1, 1), (1, 2), (1, 3), (1, 5),
(2, 1), (2, 2), (2, 3), (2, 5), (2, 6),
(3, 5), (3, 6),
(4, 1), (4, 2), (4, 3), (4, 5),
(5, 1), (5, 2), (5, 3), (5, 5), (5, 6),
(6, 2), (6, 4), (6, 5),
(7, 2), (7, 5), (7, 6);

-- Ajusta histórico temporal do veículo 2 e 5 para demonstrar evolução histórica de preços (Cap. 7)
UPDATE aura_motors.historico_preco_veiculo
SET valido_de = '2026-01-10 09:00:00',
    valido_ate = '2026-06-01 00:00:00',
    preco = 239900.00
WHERE id_veiculo = 2;

INSERT INTO aura_motors.historico_preco_veiculo (id_veiculo, preco, valido_de, valido_ate) VALUES
(2, 245000.00, '2026-06-01 00:00:00', '2026-09-15 00:00:00'),
(2, 249900.00, '2026-09-15 00:00:00', NULL);

UPDATE aura_motors.historico_preco_veiculo
SET valido_de = '2026-02-01 09:00:00',
    valido_ate = '2026-08-01 00:00:00',
    preco = 219000.00
WHERE id_veiculo = 5;

INSERT INTO aura_motors.historico_preco_veiculo (id_veiculo, preco, valido_de, valido_ate) VALUES
(5, 212000.00, '2026-08-01 00:00:00', NULL);

-- Cargos normalizados (3NF/BCNF)
INSERT INTO aura_motors.cargo (nome_cargo, comissao_percentual) VALUES
('Vendedor Junior', 1.50),
('Vendedor Senior', 2.50),
('Gerente de Vendas', 3.50);

-- Pessoas (Superclasse - Cap. 6)
INSERT INTO aura_motors.pessoa (nome, cpf, data_cadastro) VALUES
('Carlos Eduardo', '111.222.333-44', '2026-03-15'),
('Fernando Souza', '555.666.777-88', '2025-11-01'),
('Mariana Lima',   '222.333.444-55', '2026-05-20'),
('Rafael Mendes',  '999.888.777-66', '2026-01-10');

-- Telefones multivalorados (1NF / 4NF - Cap. 6)
INSERT INTO aura_motors.pessoa_telefone (id_pessoa, telefone, tipo) VALUES
(1, '(63) 99999-1111', 'Celular'),
(1, '(63) 3215-4400',  'Comercial'),
(2, '(63) 98888-2222', 'Celular'),
(3, '(62) 99777-3333', 'Celular'),
(3, '(62) 3091-8899',  'Residencial'),
(4, '(63) 99123-4567', 'Celular');

-- Especialização sobreposta (Cap. 6): Fernando Souza (id=2) é Colaborador E também Cliente!
INSERT INTO aura_motors.cliente (id_cliente, email) VALUES
(1, 'carlos@email.com'),
(2, 'fernando.souza@auramotors.com'),
(3, 'mariana.lima@email.com');

INSERT INTO aura_motors.colaborador (id_colaborador, id_cargo) VALUES
(2, 2),
(4, 3);

-- Venda inicial (trigger atualiza venda.valor_total automaticamente para 225000.00)
INSERT INTO aura_motors.venda (data_venda, id_cliente, id_colaborador) VALUES
('2026-09-10', 1, 2);

INSERT INTO aura_motors.item_venda (id_venda, id_veiculo, preco_praticado) VALUES
(1, 1, 225000.00);

-- Eventos com Herança de Tabelas (Cap. 8 - INHERITS)
INSERT INTO aura_motors.evento_manutencao (id_veiculo, data_evento, descricao, oficina, tipo_servico, custo) VALUES
(7, '2026-10-05 10:30:00', 'Revisão de 30.000 km com troca de óleo, filtros e pastilhas de freio.', 'Oficina Aura Motors Goiânia', 'Revisão Preventiva', 1850.00),
(2, '2026-09-20 14:00:00', 'Vitrificação de pintura e higienização pré-entrega.', 'Estética Automotiva Aura', 'Estética', 1200.00),
(6, '2026-09-28 08:45:00', 'Alinhamento, balanceamento e revisão de tração 4x4.', 'Oficina Aura Motors Araguaína', 'Alinhamento e Tração', 980.00);

INSERT INTO aura_motors.evento_test_drive (id_veiculo, data_evento, descricao, id_cliente, id_colaborador, duracao_minutos, avaliacao) VALUES
(2, '2026-10-01 16:00:00', 'Test-drive urbano e rodoviário na Avenida Teotônio Segurado.', 3, 2, 35, 5),
(5, '2026-10-03 11:15:00', 'Teste do modo elétrico silencioso em trajeto urbano.', 1, 4, 25, 5),
(4, '2026-10-08 15:20:00', 'Avaliação de conforto e assistentes de condução na rodovia.', 3, 4, 40, 4);
