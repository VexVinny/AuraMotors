import os
import sys
from datetime import date

STATUS_DISPONIVEL = 'Disponível'
STATUS_VENDIDO = 'Vendido'

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from conexao import abrir_conexao


def _linhas_como_dict(cursor):
    colunas = [col[0] for col in cursor.description]
    return [dict(zip(colunas, linha)) for linha in cursor.fetchall()]


def _veiculo_ja_vendido(cursor, id_veiculo):
    """Retorna True se o veículo já está vinculado a algum item de venda."""
    cursor.execute(
        'SELECT 1 FROM aura_motors.item_venda WHERE id_veiculo = ?;',
        (int(id_veiculo),)
    )
    return cursor.fetchone() is not None


def listar_vendas():
    """[INNER JOIN normalizado] Lista vendas trazendo nome do cliente e do
    colaborador a partir da superclasse pessoa, cargo e quantidade de itens.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        query = '''
            SELECT
                v.id_venda,
                v.data_venda,
                v.valor_total,
                v.id_cliente,
                pc.nome AS nome_cliente,
                v.id_colaborador,
                pcol.nome AS nome_colaborador,
                cg.nome_cargo AS cargo_colaborador,
                COUNT(iv.id_item) AS qtd_itens
            FROM aura_motors.venda v
            JOIN aura_motors.cliente c        ON v.id_cliente = c.id_cliente
            JOIN aura_motors.pessoa pc        ON c.id_cliente = pc.id_pessoa
            JOIN aura_motors.colaborador col  ON v.id_colaborador = col.id_colaborador
            JOIN aura_motors.pessoa pcol      ON col.id_colaborador = pcol.id_pessoa
            JOIN aura_motors.cargo cg         ON col.id_cargo = cg.id_cargo
            LEFT JOIN aura_motors.item_venda iv ON v.id_venda = iv.id_venda
            GROUP BY
                v.id_venda, v.data_venda, v.valor_total, v.id_cliente,
                pc.nome, v.id_colaborador, pcol.nome, cg.nome_cargo
            ORDER BY v.id_venda DESC;
        '''
        cursor.execute(query)
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao buscar vendas com JOIN: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def buscar_venda_por_id(id_venda):
    """[SELECT] Busca os dados de uma venda específica pelo ID."""
    conexao = abrir_conexao()
    if not conexao:
        return None

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT id_venda, data_venda, valor_total, id_cliente, id_colaborador
            FROM aura_motors.venda
            WHERE id_venda = ?;
        ''', (int(id_venda),))
        row = cursor.fetchone()
        if not row:
            return None
        colunas = [col[0] for col in cursor.description]
        return dict(zip(colunas, row))
    except Exception as e:
        print(f"Erro ao buscar venda por ID: {e}")
        return None
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def registrar_venda(id_cliente, id_colaborador, id_veiculo, preco_praticado=None):
    """[Transação INSERT + UPDATE] Cria venda, insere item_venda (o trigger
    recalcula venda.valor_total automaticamente) e altera status do veículo para 'Vendido'.
    """
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()

        cursor.execute(
            'SELECT preco, status::text FROM aura_motors.veiculo WHERE id_veiculo = ?;',
            (int(id_veiculo),)
        )
        resultado = cursor.fetchone()
        if not resultado:
            print(f"Veículo {id_veiculo} não encontrado.")
            return False

        preco_tabela, status_atual = resultado[0], resultado[1]
        if status_atual == STATUS_VENDIDO or _veiculo_ja_vendido(cursor, id_veiculo):
            print(f"Veículo {id_veiculo} já foi vendido.")
            return False

        valor_item = float(preco_praticado) if preco_praticado is not None else float(preco_tabela)

        cursor.execute('''
            INSERT INTO aura_motors.venda (data_venda, id_cliente, id_colaborador)
            VALUES (?, ?, ?)
            RETURNING id_venda;
        ''', (date.today(), int(id_cliente), int(id_colaborador)))
        id_venda = cursor.fetchone()[0]

        # O trigger trg_sincronizar_valor_total_venda atualiza venda.valor_total
        cursor.execute('''
            INSERT INTO aura_motors.item_venda (id_venda, id_veiculo, preco_praticado)
            VALUES (?, ?, ?);
        ''', (id_venda, int(id_veiculo), valor_item))

        cursor.execute(
            'UPDATE aura_motors.veiculo SET status = CAST(? AS aura_motors.status_veiculo) WHERE id_veiculo = ?;',
            (STATUS_VENDIDO, int(id_veiculo))
        )

        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao registrar venda: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def atualizar_venda(id_venda, id_cliente, id_colaborador):
    """[UPDATE] Atualiza cliente e colaborador de uma venda.
    O valor_total é derivado dos itens e mantido por trigger.
    """
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            UPDATE aura_motors.venda
            SET id_cliente = ?, id_colaborador = ?
            WHERE id_venda = ?;
        ''', (int(id_cliente), int(id_colaborador), int(id_venda)))
        if cursor.rowcount == 0:
            conexao.rollback()
            return False
        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao atualizar venda: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_venda(id_venda):
    """[DELETE + UPDATE] Devolve veículos da venda para 'Disponível' e remove
    a venda (ON DELETE CASCADE remove item_venda automaticamente).
    """
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            UPDATE aura_motors.veiculo
            SET status = CAST(? AS aura_motors.status_veiculo)
            WHERE id_veiculo IN (
                SELECT id_veiculo FROM aura_motors.item_venda WHERE id_venda = ?
            );
        ''', (STATUS_DISPONIVEL, int(id_venda)))

        cursor.execute('DELETE FROM aura_motors.venda WHERE id_venda = ?;', (int(id_venda),))
        if cursor.rowcount == 0:
            conexao.rollback()
            return False

        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao remover venda: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def listar_itens_da_venda(id_venda):
    """[JOIN] Lista itens de uma venda com detalhes normalizados do veículo."""
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT
                iv.id_item,
                iv.id_venda,
                iv.id_veiculo,
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                v.ano_fabricacao,
                v.cor,
                iv.preco_praticado
            FROM aura_motors.item_venda iv
            JOIN aura_motors.veiculo v         ON iv.id_veiculo = v.id_veiculo
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            WHERE iv.id_venda = ?
            ORDER BY iv.id_item;
        ''', (int(id_venda),))
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao listar itens da venda: {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def adicionar_item_venda(id_venda, id_veiculo, preco_praticado=None):
    """[INSERT + UPDATE + Trigger] Adiciona veículo à venda e marca como vendido.
    O trigger trg_sincronizar_valor_total_venda recalcula venda.valor_total.
    """
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute(
            'SELECT preco, status::text FROM aura_motors.veiculo WHERE id_veiculo = ?;',
            (int(id_veiculo),)
        )
        resultado = cursor.fetchone()
        if not resultado:
            print(f"Veículo {id_veiculo} não encontrado.")
            return False

        preco_tabela, status_atual = resultado[0], resultado[1]
        if status_atual == STATUS_VENDIDO or _veiculo_ja_vendido(cursor, id_veiculo):
            print(f"Veículo {id_veiculo} já foi vendido.")
            return False

        valor_item = float(preco_praticado) if preco_praticado is not None else float(preco_tabela)

        cursor.execute('''
            INSERT INTO aura_motors.item_venda (id_venda, id_veiculo, preco_praticado)
            VALUES (?, ?, ?);
        ''', (int(id_venda), int(id_veiculo), valor_item))

        cursor.execute(
            'UPDATE aura_motors.veiculo SET status = CAST(? AS aura_motors.status_veiculo) WHERE id_veiculo = ?;',
            (STATUS_VENDIDO, int(id_veiculo))
        )

        conexao.commit()
        return True
    except Exception as e:
        print(f"\n[ERRO SQL - ITEM VENDA]: {e}\n")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_item_venda(id_item, id_venda):
    """[DELETE + UPDATE + Trigger] Remove item da venda, devolve veículo para
    'Disponível' e o trigger recalcula venda.valor_total automaticamente.
    """
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute(
            'SELECT id_veiculo FROM aura_motors.item_venda WHERE id_item = ? AND id_venda = ?;',
            (int(id_item), int(id_venda))
        )
        resultado = cursor.fetchone()
        if not resultado:
            print(f"Item {id_item} não encontrado na venda {id_venda}.")
            return False

        id_veiculo = resultado[0]

        cursor.execute('DELETE FROM aura_motors.item_venda WHERE id_item = ?;', (int(id_item),))
        cursor.execute(
            'UPDATE aura_motors.veiculo SET status = CAST(? AS aura_motors.status_veiculo) WHERE id_veiculo = ?;',
            (STATUS_DISPONIVEL, id_veiculo)
        )

        conexao.commit()
        return True
    except Exception as e:
        print(f"Erro ao remover item da venda: {e}")
        conexao.rollback()
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def listar_veiculos_nunca_vendidos():
    """[Operação de Conjunto EXCEPT] Retorna veículos do estoque que nunca
    participaram de nenhum item_venda, com marca, modelo, ano, cor e preço.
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
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                v.ano_fabricacao,
                v.cor,
                v.preco,
                v.status::text AS status
            FROM aura_motors.veiculo v
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            EXCEPT
            SELECT
                v.id_veiculo,
                m.nome_marca AS marca,
                mv.nome_modelo AS modelo,
                v.ano_fabricacao,
                v.cor,
                v.preco,
                v.status::text AS status
            FROM aura_motors.veiculo v
            JOIN aura_motors.modelo_veiculo mv ON v.id_modelo = mv.id_modelo
            JOIN aura_motors.marca m           ON mv.id_marca = m.id_marca
            JOIN aura_motors.item_venda iv     ON v.id_veiculo = iv.id_veiculo
            ORDER BY id_veiculo;
        '''
        cursor.execute(query)
        return _linhas_como_dict(cursor)
    except Exception as e:
        print(f"Erro ao buscar veículos nunca vendidos (EXCEPT): {e}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()
