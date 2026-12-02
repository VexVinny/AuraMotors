import json
import os
import sys
import pyodbc

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from conexao import abrir_conexao


def _linhas_como_dict(cursor):
    colunas = [col[0] for col in cursor.description]
    return [dict(zip(colunas, linha)) for linha in cursor.fetchall()]


def _normalizar_json(especificacoes_extras):
    if especificacoes_extras is None or especificacoes_extras == "":
        return "{}"
    if isinstance(especificacoes_extras, str):
        json.loads(especificacoes_extras)
        return especificacoes_extras
    return json.dumps(especificacoes_extras, ensure_ascii=False)


def _normalizar_tags(tags):
    if not tags:
        return []
    if isinstance(tags, str):
        return [t.strip() for t in tags.split(",") if t.strip()]
    return [str(t).strip() for t in tags if str(t).strip()]




def listar_veiculos():
    """[JOIN sem perdas - Cap. 7] Lista veículos reconstruindo modelo, marca,
    montadora, categoria, filial e opcionais a partir do esquema normalizado.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        query = '''
            SELECT
                v.id_veiculo,
                v.id_modelo,
                v.id_filial,
                mv.nome_modelo AS modelo,
                m.id_marca,
                m.nome_marca AS marca,
                mt.id_montadora,
                mt.nome_montadora AS montadora,
                c.id_categoria,
                c.nome_categoria AS categoria,
                f.nome_filial AS filial,
                (f.endereco).cidade AS cidade_filial,
                (f.endereco).estado AS estado_filial,
                v.ano_fabricacao,
                v.cor,
                v.motorizacao,
                v.quilometragem,
                v.preco,
                v.status::text AS status,
                v.especificacoes_extras::text AS especificacoes_extras,
                array_to_string(v.tags, ', ') AS tags_texto,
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
                v.id_veiculo, mv.nome_modelo, m.id_marca, m.nome_marca,
                mt.id_montadora, mt.nome_montadora, c.id_categoria,
                c.nome_categoria, f.nome_filial, f.endereco
            ORDER BY v.id_veiculo;
        '''
        cursor.execute(query)
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao buscar veículos: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def filtrar_veiculos(
    marca=None,
    modelo=None,
    categoria=None,
    cor=None,
    motorizacao=None,
    ano_min=None,
    ano_max=None,
    km_max=None,
    preco_min=None,
    preco_max=None,
    status=None,
):
    """[Minimundo] Consulta combinada por marca e características específicas
    (modelo, categoria/tipo, cor, motorização, ano, quilometragem, preço e status).
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    condicoes = []
    params = []

    if marca:
        condicoes.append("marca ILIKE ?")
        params.append(f"%{marca.strip()}%")
    if modelo:
        condicoes.append("modelo ILIKE ?")
        params.append(f"%{modelo.strip()}%")
    if categoria:
        condicoes.append("categoria ILIKE ?")
        params.append(f"%{categoria.strip()}%")
    if cor:
        condicoes.append("cor ILIKE ?")
        params.append(f"%{cor.strip()}%")
    if motorizacao:
        condicoes.append("motorizacao ILIKE ?")
        params.append(f"%{motorizacao.strip()}%")
    if ano_min is not None and ano_min != "":
        condicoes.append("ano_fabricacao >= ?")
        params.append(int(ano_min))
    if ano_max is not None and ano_max != "":
        condicoes.append("ano_fabricacao <= ?")
        params.append(int(ano_max))
    if km_max is not None and km_max != "":
        condicoes.append("quilometragem <= ?")
        params.append(int(km_max))
    if preco_min is not None and preco_min != "":
        condicoes.append("preco >= ?")
        params.append(float(preco_min))
    if preco_max is not None and preco_max != "":
        condicoes.append("preco <= ?")
        params.append(float(preco_max))
    if status:
        condicoes.append("status = ?")
        params.append(status.strip())

    where_sql = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""

    cursor = None
    try:
        cursor = conexao.cursor()
        query = f'''
            SELECT
                id_veiculo, modelo, marca, montadora, categoria,
                ano_fabricacao, cor, motorizacao, quilometragem,
                preco, status, filial, cidade_filial, estado_filial,
                especificacoes_extras::text AS especificacoes_extras,
                array_to_string(tags, ', ') AS tags_texto,
                opcionais
            FROM aura_motors.vw_catalogo_veiculos
            {where_sql}
            ORDER BY preco ASC, ano_fabricacao DESC;
        '''
        cursor.execute(query, params)
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao filtrar veículos: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_veiculo(
    id_modelo,
    id_filial,
    ano_fabricacao,
    cor,
    motorizacao,
    quilometragem,
    preco,
    status='Disponível',
    especificacoes_extras=None,
    tags=None,
    descricao_anuncio='',
):
    """[INSERT] Cadastra um veículo normalizado.
    O trigger trg_registrar_historico_preco grava automaticamente o preço inicial.
    """
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        json_specs = _normalizar_json(especificacoes_extras)
        tags_lista = _normalizar_tags(tags)
        tags_pg = "{" + ",".join(f'"{t.replace(chr(34), "")}"' for t in tags_lista) + "}"

        cursor = conexao.cursor()
        query = '''
            INSERT INTO aura_motors.veiculo (
                id_modelo, id_filial, ano_fabricacao, cor, motorizacao,
                quilometragem, preco, status, especificacoes_extras,
                tags, descricao_anuncio
            )
            VALUES (
                ?, ?, ?, ?, ?,
                ?, ?, CAST(? AS aura_motors.status_veiculo), CAST(? AS jsonb),
                CAST(? AS text[]), ?
            )
            RETURNING id_veiculo;
        '''
        cursor.execute(query, (
            int(id_modelo),
            int(id_filial),
            int(ano_fabricacao),
            cor.strip(),
            motorizacao.strip(),
            int(quilometragem),
            float(preco),
            status.strip(),
            json_specs,
            tags_pg,
            (descricao_anuncio or '').strip(),
        ))
        id_veiculo = cursor.fetchone()[0]
        conexao.commit()
        print(f"Veículo cadastrado! ID: {id_veiculo}")
        return True
    except Exception as e:
        print(f"Erro ao cadastrar veículo: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def atualizar_veiculo(
    id_veiculo,
    id_modelo=None,
    id_filial=None,
    ano_fabricacao=None,
    cor=None,
    motorizacao=None,
    quilometragem=None,
    preco=None,
    status=None,
    especificacoes_extras=None,
    tags=None,
    descricao_anuncio=None,
):
    """[UPDATE] Atualiza campos informados de um veículo.
    Se o preço mudar, o trigger fecha o intervalo anterior e abre um novo
    registro em historico_preco_veiculo (Cap. 7 - Dados Temporais).
    """
    set_parts = []
    params = []

    mapeamento_simples = {
        "id_modelo": id_modelo,
        "id_filial": id_filial,
        "ano_fabricacao": ano_fabricacao,
        "cor": cor,
        "motorizacao": motorizacao,
        "quilometragem": quilometragem,
        "preco": preco,
        "descricao_anuncio": descricao_anuncio,
    }
    for col, val in mapeamento_simples.items():
        if val is not None:
            set_parts.append(f"{col} = ?")
            params.append(val)

    if status is not None:
        set_parts.append("status = CAST(? AS aura_motors.status_veiculo)")
        params.append(status.strip())

    if especificacoes_extras is not None:
        try:
            json_specs = _normalizar_json(especificacoes_extras)
        except Exception as e:
            print(f"JSON inválido em especificacoes_extras: {e}")
            return False
        set_parts.append("especificacoes_extras = CAST(? AS jsonb)")
        params.append(json_specs)

    if tags is not None:
        tags_lista = _normalizar_tags(tags)
        tags_pg = "{" + ",".join(f'"{t.replace(chr(34), "")}"' for t in tags_lista) + "}"
        set_parts.append("tags = CAST(? AS text[])")
        params.append(tags_pg)

    if not set_parts:
        print("Aviso: nenhum campo informado para atualizar o veículo.")
        return False

    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        query = f'UPDATE aura_motors.veiculo SET {", ".join(set_parts)} WHERE id_veiculo = ?;'
        cursor.execute(query, (*params, int(id_veiculo)))

        if cursor.rowcount == 0:
            print(f"Aviso: nenhum veículo encontrado com ID {id_veiculo}.")
            conexao.rollback()
            return False

        conexao.commit()
        print(f"Veículo {id_veiculo} atualizado com sucesso!")
        return True
    except Exception as e:
        print(f"Erro ao atualizar veículo: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_veiculo(id_veiculo):
    """[DELETE] Remove um veículo pelo ID (respeitando integridade referencial)."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('DELETE FROM aura_motors.veiculo WHERE id_veiculo = ?;', (int(id_veiculo),))
        if cursor.rowcount == 0:
            print(f"Aviso: nenhum veículo encontrado com ID {id_veiculo}.")
            conexao.rollback()
            return False

        conexao.commit()
        print(f"Veículo {id_veiculo} removido com sucesso!")
        return True
    except pyodbc.IntegrityError:
        print(f"Erro de integridade: veículo {id_veiculo} possui venda associada.")
        conexao.rollback()
        return False
    except Exception as e:
        print(f"Erro ao remover veículo: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# MODELOS DE VEÍCULOS (BCNF: modelo -> marca, categoria)
# =============================================================================

def listar_modelos():
    """[JOIN] Lista modelos com suas marcas, montadoras e categorias."""
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT
                mv.id_modelo,
                mv.nome_modelo,
                mv.id_marca,
                m.nome_marca,
                mt.nome_montadora,
                mv.id_categoria,
                c.nome_categoria
            FROM aura_motors.modelo_veiculo mv
            JOIN aura_motors.marca m      ON mv.id_marca = m.id_marca
            JOIN aura_motors.montadora mt ON m.id_montadora = mt.id_montadora
            JOIN aura_motors.categoria c  ON mv.id_categoria = c.id_categoria
            ORDER BY mv.id_modelo;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao buscar modelos: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_modelo(nome_modelo, id_marca, id_categoria):
    """[INSERT] Cadastra um novo modelo de veículo vinculado à marca e categoria."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            INSERT INTO aura_motors.modelo_veiculo (nome_modelo, id_marca, id_categoria)
            VALUES (?, ?, ?)
            RETURNING id_modelo;
        ''', (nome_modelo.strip(), int(id_marca), int(id_categoria)))
        cursor.fetchone()
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao cadastrar modelo: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def atualizar_modelo(id_modelo, nome_modelo, id_marca, id_categoria):
    """[UPDATE] Atualiza dados de um modelo de veículo."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            UPDATE aura_motors.modelo_veiculo
            SET nome_modelo = ?, id_marca = ?, id_categoria = ?
            WHERE id_modelo = ?;
        ''', (nome_modelo.strip(), int(id_marca), int(id_categoria), int(id_modelo)))
        if cursor.rowcount == 0:
            conexao.rollback()
            return False
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao atualizar modelo: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_modelo(id_modelo):
    """[DELETE] Remove um modelo pelo ID."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('DELETE FROM aura_motors.modelo_veiculo WHERE id_modelo = ?;', (int(id_modelo),))
        if cursor.rowcount == 0:
            conexao.rollback()
            return False
        conexao.commit()
        return True
    except pyodbc.IntegrityError:
        print(f"Erro de integridade: modelo {id_modelo} está em uso por veículos.")
        conexao.rollback()
        return False
    except Exception as e:
        print(f"Erro ao remover modelo: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# MARCAS (BCNF: id_marca -> id_montadora)
# =============================================================================

def listar_marcas():
    """[JOIN] Lista marcas e sua montadora controladora."""
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT m.id_marca, m.nome_marca, m.id_montadora, mt.nome_montadora
            FROM aura_motors.marca m
            JOIN aura_motors.montadora mt ON m.id_montadora = mt.id_montadora
            ORDER BY m.id_marca;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao buscar marcas: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_marca(nome_marca, id_montadora):
    """[INSERT] Registra uma marca associada à sua montadora (BCNF)."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            INSERT INTO aura_motors.marca (nome_marca, id_montadora)
            VALUES (?, ?)
            RETURNING id_marca;
        ''', (nome_marca.strip(), int(id_montadora)))
        cursor.fetchone()
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao cadastrar marca: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def atualizar_marca(id_marca, nome_marca, id_montadora=None):
    """[UPDATE] Atualiza nome e/ou montadora de uma marca."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        if id_montadora is not None:
            cursor.execute('''
                UPDATE aura_motors.marca
                SET nome_marca = ?, id_montadora = ?
                WHERE id_marca = ?;
            ''', (nome_marca.strip(), int(id_montadora), int(id_marca)))
        else:
            cursor.execute('''
                UPDATE aura_motors.marca
                SET nome_marca = ?
                WHERE id_marca = ?;
            ''', (nome_marca.strip(), int(id_marca)))

        if cursor.rowcount == 0:
            conexao.rollback()
            return False
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao atualizar marca: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_marca(id_marca):
    """[DELETE] Remove uma marca pelo ID."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('DELETE FROM aura_motors.marca WHERE id_marca = ?;', (int(id_marca),))
        if cursor.rowcount == 0:
            conexao.rollback()
            return False
        conexao.commit()
        return True
    except pyodbc.IntegrityError:
        print(f"Erro de integridade: marca {id_marca} está vinculada a modelos.")
        conexao.rollback()
        return False
    except Exception as e:
        print(f"Erro ao remover marca: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# MONTADORAS
# =============================================================================

def listar_montadoras():
    """[SELECT] Lista todas as montadoras cadastradas."""
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT id_montadora, nome_montadora, pais_origem
            FROM aura_motors.montadora
            ORDER BY id_montadora;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao buscar montadoras: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_montadora(nome_montadora, pais_origem='Não informado'):
    """[INSERT] Cadastra uma nova montadora."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            INSERT INTO aura_motors.montadora (nome_montadora, pais_origem)
            VALUES (?, ?)
            RETURNING id_montadora;
        ''', (nome_montadora.strip(), (pais_origem or 'Não informado').strip()))
        cursor.fetchone()
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao cadastrar montadora: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def atualizar_montadora(id_montadora, nome_montadora, pais_origem=None):
    """[UPDATE] Atualiza nome e/ou país de origem de uma montadora."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        if pais_origem is not None:
            cursor.execute('''
                UPDATE aura_motors.montadora
                SET nome_montadora = ?, pais_origem = ?
                WHERE id_montadora = ?;
            ''', (nome_montadora.strip(), pais_origem.strip(), int(id_montadora)))
        else:
            cursor.execute('''
                UPDATE aura_motors.montadora
                SET nome_montadora = ?
                WHERE id_montadora = ?;
            ''', (nome_montadora.strip(), int(id_montadora)))

        if cursor.rowcount == 0:
            conexao.rollback()
            return False
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao atualizar montadora: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_montadora(id_montadora):
    """[DELETE] Remove uma montadora pelo ID."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('DELETE FROM aura_motors.montadora WHERE id_montadora = ?;', (int(id_montadora),))
        if cursor.rowcount == 0:
            conexao.rollback()
            return False
        conexao.commit()
        return True
    except pyodbc.IntegrityError:
        print(f"Erro de integridade: montadora {id_montadora} está vinculada a marcas.")
        conexao.rollback()
        return False
    except Exception as e:
        print(f"Erro ao remover montadora: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# CATEGORIAS (tipo_veiculo do Minimundo)
# =============================================================================

def listar_categorias():
    """[SELECT] Lista todas as categorias de veículos."""
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT id_categoria, nome_categoria
            FROM aura_motors.categoria
            ORDER BY id_categoria;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao buscar categorias: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_categoria(nome_categoria):
    """[INSERT] Registra uma nova categoria de veículo."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute(
            'INSERT INTO aura_motors.categoria (nome_categoria) VALUES (?);',
            (nome_categoria.strip(),)
        )
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao cadastrar categoria: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def atualizar_categoria(id_categoria, nome_categoria):
    """[UPDATE] Atualiza o nome de uma categoria."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute(
            'UPDATE aura_motors.categoria SET nome_categoria = ? WHERE id_categoria = ?;',
            (nome_categoria.strip(), int(id_categoria))
        )
        if cursor.rowcount == 0:
            conexao.rollback()
            return False
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao atualizar categoria: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_categoria(id_categoria):
    """[DELETE] Remove uma categoria pelo ID."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute(
            'DELETE FROM aura_motors.categoria WHERE id_categoria = ?;',
            (int(id_categoria),)
        )
        if cursor.rowcount == 0:
            conexao.rollback()
            return False
        conexao.commit()
        return True
    except pyodbc.IntegrityError:
        print(f"Erro de integridade: categoria {id_categoria} está em uso por modelos.")
        conexao.rollback()
        return False
    except Exception as e:
        print(f"Erro ao remover categoria: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# FILIAIS (Cap. 8 - UDT Composto + Dados Espaciais POINT/CIRCLE)
# =============================================================================

def listar_filiais():
    """[SELECT com UDT e Espacial] Lista filiais decompondo o tipo composto
    endereco_composto e as coordenadas do tipo POINT.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT
                id_filial,
                nome_filial,
                (endereco).logradouro AS logradouro,
                (endereco).numero AS numero,
                (endereco).bairro AS bairro,
                (endereco).cidade AS cidade,
                (endereco).estado AS estado,
                (endereco).cep AS cep,
                localizacao[0] AS latitude,
                localizacao[1] AS longitude,
                radius(area_cobertura) AS raio_graus
            FROM aura_motors.filial
            ORDER BY id_filial;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao buscar filiais: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_filial(
    nome_filial,
    logradouro,
    numero,
    bairro,
    cidade,
    estado,
    cep,
    latitude,
    longitude,
    raio_graus=1.5,
):
    """[INSERT com UDT e Espacial] Cadastra filial usando ROW(...)::endereco_composto,
    POINT(lat, lon) e CIRCLE(POINT(lat, lon), raio).
    """
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            INSERT INTO aura_motors.filial (nome_filial, endereco, localizacao, area_cobertura)
            VALUES (
                ?,
                ROW(?, ?, ?, ?, ?, ?)::aura_motors.endereco_composto,
                POINT(?, ?),
                CIRCLE(POINT(?, ?), ?)
            );
        ''', (
            nome_filial.strip(),
            logradouro.strip(),
            numero.strip(),
            bairro.strip(),
            cidade.strip(),
            estado.strip().upper()[:2],
            cep.strip(),
            float(latitude),
            float(longitude),
            float(latitude),
            float(longitude),
            float(raio_graus),
        ))
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao cadastrar filial: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# OPCIONAIS (4NF - Tabela Associativa N:N)
# =============================================================================

def listar_opcionais():
    """[SELECT] Lista todos os opcionais disponíveis para associação."""
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('SELECT id_opcional, nome_opcional FROM aura_motors.opcional ORDER BY nome_opcional;')
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao buscar opcionais: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_opcional(nome_opcional):
    """[INSERT] Cadastra um novo opcional no catálogo."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute(
            'INSERT INTO aura_motors.opcional (nome_opcional) VALUES (?);',
            (nome_opcional.strip(),)
        )
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao cadastrar opcional: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def associar_opcional_veiculo(id_veiculo, id_opcional):
    """[INSERT N:N - 4NF] Vincula um opcional a um veículo."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            INSERT INTO aura_motors.veiculo_opcional (id_veiculo, id_opcional)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING;
        ''', (int(id_veiculo), int(id_opcional)))
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao associar opcional ao veículo: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_opcional_veiculo(id_veiculo, id_opcional):
    """[DELETE N:N - 4NF] Remove a associação de um opcional a um veículo."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            DELETE FROM aura_motors.veiculo_opcional
            WHERE id_veiculo = ? AND id_opcional = ?;
        ''', (int(id_veiculo), int(id_opcional)))
        conexao.commit()
        return cursor.rowcount > 0
    except Exception as e:
        print(f"Erro ao remover opcional do veículo: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()
