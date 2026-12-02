import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from conexao import abrir_conexao


def _linhas_como_dict(cursor):
    colunas = [col[0] for col in cursor.description]
    return [dict(zip(colunas, linha)) for linha in cursor.fetchall()]


# =============================================================================
# 1. DADOS TEMPORAIS (Cap. 7 - Modeling Temporal Data)
# =============================================================================

def consultar_historico_precos(id_veiculo=None):
    """[Dados Temporais - Cap. 7] Lista a linha do tempo de preços de um veículo
    (ou de todos), exibindo o intervalo de validade [valido_de, valido_ate).
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        filtro = "WHERE hp.id_veiculo = ?" if id_veiculo is not None else ""
        params = (int(id_veiculo),) if id_veiculo is not None else ()

        query = f'''
            SELECT
                hp.id_historico,
                hp.id_veiculo,
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                v.ano_fabricacao,
                hp.preco,
                hp.valido_de,
                hp.valido_ate,
                CASE
                    WHEN hp.valido_ate IS NULL THEN 'Vigente'
                    ELSE 'Histórico'
                END AS situacao
            FROM aura_motors.historico_preco_veiculo hp
            JOIN aura_motors.veiculo v         ON hp.id_veiculo = v.id_veiculo
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            {filtro}
            ORDER BY hp.id_veiculo, hp.valido_de DESC;
        '''
        cursor.execute(query, params)
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao consultar histórico de preços: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def consultar_preco_na_data(id_veiculo, data_referencia):
    """[Snapshot Temporal - Cap. 7] Retorna qual era o preço vigente de um
    veículo em uma data/instante específico (formato 'YYYY-MM-DD' ou timestamp).
    """
    conexao = abrir_conexao()
    if not conexao:
        return None

    cursor = None
    try:
        cursor = conexao.cursor()
        query = '''
            SELECT
                hp.id_veiculo,
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                hp.preco,
                hp.valido_de,
                hp.valido_ate
            FROM aura_motors.historico_preco_veiculo hp
            JOIN aura_motors.veiculo v         ON hp.id_veiculo = v.id_veiculo
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            WHERE hp.id_veiculo = ?
              AND hp.valido_de <= CAST(? AS TIMESTAMP)
              AND (hp.valido_ate IS NULL OR hp.valido_ate > CAST(? AS TIMESTAMP))
            ORDER BY hp.valido_de DESC
            LIMIT 1;
        '''
        cursor.execute(query, (int(id_veiculo), data_referencia, data_referencia))
        row = cursor.fetchone()
        if not row:
            return None
        colunas = [col[0] for col in cursor.description]
        return dict(zip(colunas, row))
    except Exception as e:
        print(f"Erro ao consultar snapshot de preço: {e}")
        return None
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# 2. SEMI-ESTRUTURADOS: JSONB, ARRAYS E XML (Cap. 8)
# =============================================================================

def buscar_veiculos_por_jsonb(
    combustivel=None,
    potencia_min=None,
    cambio=None,
    tracao=None,
):
    """[JSONB - Cap. 8] Filtra veículos consultando atributos flexíveis dentro
    da coluna JSONB `especificacoes_extras` via operador `->>` e cast numérico.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    condicoes = []
    params = []

    if combustivel:
        condicoes.append("v.especificacoes_extras->>'combustivel' ILIKE ?")
        params.append(f"%{combustivel.strip()}%")
    if potencia_min is not None and potencia_min != "":
        condicoes.append("(v.especificacoes_extras->>'potencia_cv')::INT >= ?")
        params.append(int(potencia_min))
    if cambio:
        condicoes.append("v.especificacoes_extras->>'cambio' ILIKE ?")
        params.append(f"%{cambio.strip()}%")
    if tracao:
        condicoes.append("v.especificacoes_extras->>'tracao' ILIKE ?")
        params.append(f"%{tracao.strip()}%")

    where_sql = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""

    cursor = None
    try:
        cursor = conexao.cursor()
        query = f'''
            SELECT
                v.id_veiculo,
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                v.ano_fabricacao,
                v.preco,
                v.status::text AS status,
                v.especificacoes_extras->>'combustivel' AS combustivel,
                (v.especificacoes_extras->>'potencia_cv')::INT AS potencia_cv,
                v.especificacoes_extras->>'cambio' AS cambio,
                v.especificacoes_extras->>'tracao' AS tracao
            FROM aura_motors.veiculo v
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            {where_sql}
            ORDER BY (v.especificacoes_extras->>'potencia_cv')::INT DESC NULLS LAST;
        '''
        cursor.execute(query, params)
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro na consulta JSONB: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def buscar_veiculos_por_tags(tags_obrigatorias):
    """[Array + GIN - Cap. 8] Retorna veículos que possuem TODAS as tags
    informadas usando o operador de contenção de arrays `@>`.
    """
    if isinstance(tags_obrigatorias, str):
        tags_lista = [t.strip() for t in tags_obrigatorias.split(",") if t.strip()]
    else:
        tags_lista = [str(t).strip() for t in tags_obrigatorias if str(t).strip()]

    if not tags_lista:
        return []

    tags_pg = "{" + ",".join(f'"{t.replace(chr(34), "")}"' for t in tags_lista) + "}"

    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        query = '''
            SELECT
                v.id_veiculo,
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                v.ano_fabricacao,
                v.cor,
                v.preco,
                v.status::text AS status,
                array_to_string(v.tags, ', ') AS tags_texto
            FROM aura_motors.veiculo v
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            WHERE v.tags @> CAST(? AS TEXT[])
            ORDER BY v.preco ASC;
        '''
        cursor.execute(query, (tags_pg,))
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro na consulta por tags (Array): {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def exportar_catalogo_xml(apenas_disponiveis=True):
    """[SQL/XML - Cap. 8] Exporta o catálogo de veículos diretamente em XML
    estruturado usando `xmlelement`, `xmlattributes`, `xmlforest` e `xmlagg`.
    """
    conexao = abrir_conexao()
    if not conexao:
        return ""

    cursor = None
    try:
        cursor = conexao.cursor()
        filtro = "WHERE status = 'Disponível'" if apenas_disponiveis else ""
        query = f'''
            SELECT xmlserialize(
                CONTENT xmlelement(
                    NAME "catalogo_aura_motors",
                    xmlagg(
                        xmlelement(
                            NAME "veiculo",
                            xmlattributes(id_veiculo AS "id", status AS "status"),
                            xmlforest(
                                marca,
                                modelo,
                                categoria,
                                ano_fabricacao AS "ano",
                                cor,
                                motorizacao,
                                quilometragem,
                                preco,
                                filial,
                                opcionais
                            )
                        )
                        ORDER BY id_veiculo
                    )
                ) AS TEXT
            ) AS xml_catalogo
            FROM aura_motors.vw_catalogo_veiculos
            {filtro};
        '''
        cursor.execute(query)
        row = cursor.fetchone()
        return row[0] if row and row[0] else "<catalogo_aura_motors/>"
    except Exception as e:
        print(f"Erro ao exportar catálogo em XML: {e}")
        return ""
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# 3. DADOS TEXTUAIS / RECUPERAÇÃO DE INFORMAÇÃO (Cap. 8 - Full-Text + Ranking)
# =============================================================================

def buscar_veiculos_texto_completo(termo_busca):
    """[Full-Text Search + Relevance Ranking - Cap. 8] Busca por palavras-chave
    em português (ignorando stop-words e aplicando radicalização/stemming) e
    ordena por relevância com `ts_rank` e destaque com `ts_headline`.
    """
    if not termo_busca or not termo_busca.strip():
        return []

    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        query = '''
            WITH consulta AS (
                SELECT websearch_to_tsquery('portuguese', ?) AS tsq
            )
            SELECT
                v.id_veiculo,
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                c.nome_categoria AS categoria,
                v.ano_fabricacao,
                v.cor,
                v.motorizacao,
                v.preco,
                v.status::text AS status,
                ROUND(
                    ts_rank(
                        v.busca_texto || to_tsvector('portuguese', m.nome_marca || ' ' || mv.nome_modelo || ' ' || c.nome_categoria),
                        consulta.tsq
                    )::NUMERIC,
                    4
                ) AS relevancia,
                ts_headline(
                    'portuguese',
                    v.descricao_anuncio,
                    consulta.tsq,
                    'StartSel=[, StopSel=]'
                ) AS trecho_destaque
            FROM aura_motors.veiculo v
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            JOIN aura_motors.categoria c       ON mv.id_categoria = c.id_categoria
            CROSS JOIN consulta
            WHERE (
                v.busca_texto || to_tsvector('portuguese', m.nome_marca || ' ' || mv.nome_modelo || ' ' || c.nome_categoria)
            ) @@ consulta.tsq
            ORDER BY relevancia DESC, v.preco ASC;
        '''
        cursor.execute(query, (termo_busca.strip(),))
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro na busca textual (Full-Text Search): {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# 4. HERANÇA DE TABELAS NATIVA (Cap. 8 - Table Inheritance / INHERITS)
# =============================================================================

def listar_linha_do_tempo_veiculo(id_veiculo=None):
    """[Table Inheritance - Cap. 8] Consulta polimórfica na tabela pai
    `evento_veiculo`, retornando tanto registros de `evento_manutencao` quanto
    de `evento_test_drive`, usando `tableoid::regclass` para identificar o subtipo.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        filtro = "WHERE ev.id_veiculo = ?" if id_veiculo is not None else ""
        params = (int(id_veiculo),) if id_veiculo is not None else ()

        query = f'''
            SELECT
                ev.id_evento,
                ev.id_veiculo,
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                CASE ev.tableoid::regclass::text
                    WHEN 'aura_motors.evento_manutencao' THEN 'Manutenção'
                    WHEN 'aura_motors.evento_test_drive' THEN 'Test-Drive'
                    ELSE 'Evento Geral'
                END AS tipo_evento,
                ev.data_evento,
                ev.descricao,
                em.oficina,
                em.tipo_servico,
                em.custo,
                pc.nome AS cliente_test_drive,
                pcol.nome AS colaborador_test_drive,
                etd.duracao_minutos,
                etd.avaliacao
            FROM aura_motors.evento_veiculo ev
            JOIN aura_motors.veiculo v         ON ev.id_veiculo = v.id_veiculo
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            LEFT JOIN aura_motors.evento_manutencao em
                ON ev.id_evento = em.id_evento
               AND ev.tableoid = 'aura_motors.evento_manutencao'::regclass
            LEFT JOIN aura_motors.evento_test_drive etd
                ON ev.id_evento = etd.id_evento
               AND ev.tableoid = 'aura_motors.evento_test_drive'::regclass
            LEFT JOIN aura_motors.pessoa pc   ON etd.id_cliente = pc.id_pessoa
            LEFT JOIN aura_motors.pessoa pcol ON etd.id_colaborador = pcol.id_pessoa
            {filtro}
            ORDER BY ev.data_evento DESC;
        '''
        cursor.execute(query, params)
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao consultar linha do tempo (Herança): {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_manutencao(id_veiculo, descricao, oficina, tipo_servico, custo):
    """[INSERT em tabela filha INHERITS] Registra uma manutenção de veículo."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            INSERT INTO aura_motors.evento_manutencao
                (id_veiculo, descricao, oficina, tipo_servico, custo)
            VALUES (?, ?, ?, ?, ?);
        ''', (int(id_veiculo), descricao.strip(), oficina.strip(), tipo_servico.strip(), float(custo)))
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao registrar manutenção: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_test_drive(id_veiculo, descricao, id_cliente, id_colaborador, duracao_minutos, avaliacao=None):
    """[INSERT em tabela filha INHERITS] Registra um test-drive de veículo."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        aval = int(avaliacao) if avaliacao not in (None, "") else None
        cursor.execute('''
            INSERT INTO aura_motors.evento_test_drive
                (id_veiculo, descricao, id_cliente, id_colaborador, duracao_minutos, avaliacao)
            VALUES (?, ?, ?, ?, ?, ?);
        ''', (int(id_veiculo), descricao.strip(), int(id_cliente), int(id_colaborador), int(duracao_minutos), aval))
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao registrar test-drive: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# 5. DADOS ESPACIAIS: NEAREST-NEIGHBOR E REGIÃO (Cap. 8 - Spatial Queries)
# =============================================================================

def buscar_filiais_mais_proximas(latitude, longitude):
    """[Nearest-Neighbor Query - Cap. 8] Ordena as filiais da Aura Motors pela
    proximidade do cliente usando o operador espacial `<->` (POINT) e calcula
    a distância real aproximada em km (fórmula de Haversine) + estoque disponível.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        lat = float(latitude)
        lon = float(longitude)
        cursor = conexao.cursor()
        query = '''
            SELECT
                f.id_filial,
                f.nome_filial,
                (f.endereco).logradouro || ', ' || (f.endereco).numero || ' - ' ||
                (f.endereco).cidade || '/' || (f.endereco).estado AS endereco_formatado,
                f.localizacao[0] AS latitude,
                f.localizacao[1] AS longitude,
                ROUND((f.localizacao <-> POINT(?, ?))::NUMERIC, 4) AS distancia_euclidiana_graus,
                ROUND((
                    6371 * 2 * ASIN(SQRT(
                        POWER(SIN(RADIANS((f.localizacao[0] - ?) / 2)), 2) +
                        COS(RADIANS(?)) * COS(RADIANS(f.localizacao[0])) *
                        POWER(SIN(RADIANS((f.localizacao[1] - ?) / 2)), 2)
                    ))
                )::NUMERIC, 2) AS distancia_km,
                COUNT(v.id_veiculo) FILTER (WHERE v.status = 'Disponível') AS veiculos_disponiveis
            FROM aura_motors.filial f
            LEFT JOIN aura_motors.veiculo v ON f.id_filial = v.id_filial
            GROUP BY f.id_filial
            ORDER BY f.localizacao <-> POINT(?, ?) ASC;
        '''
        cursor.execute(query, (lat, lon, lat, lat, lon, lat, lon))
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro na consulta espacial de proximidade: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def verificar_cobertura_entrega(latitude, longitude):
    """[Region Query - Cap. 8] Verifica quais filiais cobrem a coordenada
    informada pelo cliente usando o operador de contenção espacial `<@` (CIRCLE).
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        lat = float(latitude)
        lon = float(longitude)
        cursor = conexao.cursor()
        query = '''
            SELECT
                f.id_filial,
                f.nome_filial,
                (f.endereco).cidade AS cidade,
                (f.endereco).estado AS estado,
                ROUND((radius(f.area_cobertura) * 111.0)::NUMERIC, 1) AS raio_cobertura_km,
                (POINT(?, ?) <@ f.area_cobertura) AS dentro_da_cobertura
            FROM aura_motors.filial f
            WHERE POINT(?, ?) <@ f.area_cobertura
            ORDER BY f.localizacao <-> POINT(?, ?) ASC;
        '''
        cursor.execute(query, (lat, lon, lat, lon, lat, lon))
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro na consulta de região de cobertura: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# 6. RELATÓRIOS GERENCIAIS / ANALÍTICOS (GROUP BY, WINDOW FUNCTIONS, SUBQUERY)
# =============================================================================

def relatorio_estoque_por_marca_categoria():
    """[Agregação GROUP BY] Resume o estoque por marca e categoria (quantidade,
    disponíveis, preço médio, menor preço, maior preço e valor total em pátio).
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT
                m.nome_marca AS marca,
                c.nome_categoria AS categoria,
                COUNT(v.id_veiculo) AS total_veiculos,
                COUNT(v.id_veiculo) FILTER (WHERE v.status = 'Disponível') AS disponiveis,
                ROUND(AVG(v.preco), 2) AS preco_medio,
                MIN(v.preco) AS menor_preco,
                MAX(v.preco) AS maior_preco,
                SUM(v.preco) AS valor_total_estoque
            FROM aura_motors.veiculo v
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            JOIN aura_motors.categoria c       ON mv.id_categoria = c.id_categoria
            GROUP BY m.nome_marca, c.nome_categoria
            HAVING COUNT(v.id_veiculo) >= 1
            ORDER BY valor_total_estoque DESC;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro no relatório de estoque: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def relatorio_desempenho_vendedores():
    """[VIEW + Window Function RANK] Ranking de colaboradores por faturamento
    com cálculo automático de comissão via tabela normalizada `cargo`.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT
                RANK() OVER (ORDER BY faturamento_total DESC) AS posicao,
                id_colaborador,
                nome_colaborador,
                cargo,
                comissao_percentual,
                total_vendas,
                faturamento_total,
                comissao_acumulada
            FROM aura_motors.vw_desempenho_vendas
            ORDER BY posicao, nome_colaborador;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro no relatório de vendedores: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def relatorio_veiculos_acima_media_categoria():
    """[Subconsulta Correlacionada] Retorna veículos cujo preço está acima ou
    igual à média de preço da sua própria categoria.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT
                v.id_veiculo,
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                c.nome_categoria AS categoria,
                v.preco,
                ROUND((
                    SELECT AVG(v2.preco)
                    FROM aura_motors.veiculo v2
                    JOIN aura_motors.modelo_veiculo mv2 ON v2.id_modelo = mv2.id_modelo
                    WHERE mv2.id_categoria = mv.id_categoria
                ), 2) AS media_categoria
            FROM aura_motors.veiculo v
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            JOIN aura_motors.categoria c       ON mv.id_categoria = c.id_categoria
            WHERE v.preco >= (
                SELECT AVG(v2.preco)
                FROM aura_motors.veiculo v2
                JOIN aura_motors.modelo_veiculo mv2 ON v2.id_modelo = mv2.id_modelo
                WHERE mv2.id_categoria = mv.id_categoria
            )
            ORDER BY c.nome_categoria, v.preco DESC;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro na subconsulta correlacionada: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()
