import os
import sys
import pyodbc

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from conexao import abrir_conexao


def _linhas_como_dict(cursor):
    colunas = [coluna[0] for coluna in cursor.description]
    return [dict(zip(colunas, linha)) for linha in cursor.fetchall()]


def _obter_ou_criar_pessoa(cursor, nome, cpf):
    """Reutiliza a superclasse pessoa pelo CPF (suporta especialização sobreposta
    do Cap. 6: um colaborador pode se tornar cliente sem duplicar nome/CPF).
    """
    cursor.execute('SELECT id_pessoa FROM aura_motors.pessoa WHERE cpf = ?;', (cpf,))
    existente = cursor.fetchone()
    if existente:
        return existente[0]

    cursor.execute('''
        INSERT INTO aura_motors.pessoa (nome, cpf)
        VALUES (?, ?)
        RETURNING id_pessoa;
    ''', (nome, cpf))
    return cursor.fetchone()[0]


def _limpar_pessoa_orfa(cursor, id_pessoa):
    """Remove o registro da superclasse pessoa somente se ela não for mais
    nem cliente nem colaborador.
    """
    cursor.execute('''
        DELETE FROM aura_motors.pessoa p
        WHERE p.id_pessoa = ?
          AND NOT EXISTS (SELECT 1 FROM aura_motors.cliente c WHERE c.id_cliente = p.id_pessoa)
          AND NOT EXISTS (SELECT 1 FROM aura_motors.colaborador col WHERE col.id_colaborador = p.id_pessoa);
    ''', (id_pessoa,))


# =============================================================================
# CLIENTES (Especialização de pessoa + Telefones 1NF/4NF)
# =============================================================================

def listar_clientes():
    """[JOIN + STRING_AGG] Lista clientes unindo superclasse pessoa, subclasse
    cliente e os telefones multivalorados em pessoa_telefone.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT
                c.id_cliente,
                p.nome,
                c.email,
                p.cpf,
                p.data_cadastro,
                COALESCE(
                    STRING_AGG(pt.telefone || ' (' || pt.tipo || ')', ', ' ORDER BY pt.telefone),
                    ''
                ) AS telefones,
                COALESCE(MIN(pt.telefone), '') AS telefone
            FROM aura_motors.cliente c
            JOIN aura_motors.pessoa p ON c.id_cliente = p.id_pessoa
            LEFT JOIN aura_motors.pessoa_telefone pt ON p.id_pessoa = pt.id_pessoa
            GROUP BY c.id_cliente, p.nome, c.email, p.cpf, p.data_cadastro
            ORDER BY c.id_cliente;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as erro:
        print(f"Erro ao listar clientes: {erro}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def adicionar_cliente(nome, email, cpf, telefone=None, tipo_telefone='Celular'):
    """[INSERT normalizado] Insere/reutiliza pessoa, cria subclasse cliente
    e adiciona telefone na tabela multivalorada pessoa_telefone (1NF/4NF).
    """
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        id_pessoa = _obter_ou_criar_pessoa(cursor, nome.strip(), cpf.strip())

        cursor.execute('''
            INSERT INTO aura_motors.cliente (id_cliente, email)
            VALUES (?, ?);
        ''', (id_pessoa, email.strip()))

        if telefone and telefone.strip():
            cursor.execute('''
                INSERT INTO aura_motors.pessoa_telefone (id_pessoa, telefone, tipo)
                VALUES (?, ?, ?)
                ON CONFLICT DO NOTHING;
            ''', (id_pessoa, telefone.strip(), (tipo_telefone or 'Celular').strip()))

        conexao.commit()
        print(f"\nCliente '{nome}' inserido com sucesso!")
        return True
    except Exception as erro:
        conexao.rollback()
        print(f"\nErro ao inserir cliente: {erro}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def atualizar_cliente(cpf, nome=None, email=None, telefone=None):
    """[UPDATE normalizado] Atualiza nome em pessoa, email em cliente e
    opcionalmente adiciona novo telefone em pessoa_telefone.
    """
    if nome is None and email is None and telefone is None:
        print("\nAviso: nenhum campo informado para atualizar.")
        return False

    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT c.id_cliente
            FROM aura_motors.cliente c
            JOIN aura_motors.pessoa p ON c.id_cliente = p.id_pessoa
            WHERE p.cpf = ?;
        ''', (cpf.strip(),))
        row = cursor.fetchone()
        if not row:
            conexao.rollback()
            print(f"\nAviso: Nenhum cliente encontrado com CPF {cpf}.")
            return False

        id_cliente = row[0]

        if nome is not None and nome.strip():
            cursor.execute(
                'UPDATE aura_motors.pessoa SET nome = ? WHERE id_pessoa = ?;',
                (nome.strip(), id_cliente)
            )
        if email is not None and email.strip():
            cursor.execute(
                'UPDATE aura_motors.cliente SET email = ? WHERE id_cliente = ?;',
                (email.strip(), id_cliente)
            )
        if telefone is not None and telefone.strip():
            cursor.execute('''
                INSERT INTO aura_motors.pessoa_telefone (id_pessoa, telefone, tipo)
                VALUES (?, ?, 'Celular')
                ON CONFLICT DO NOTHING;
            ''', (id_cliente, telefone.strip()))

        conexao.commit()
        print(f"\nSucesso: cliente com CPF {cpf} atualizado!")
        return True
    except Exception as erro:
        conexao.rollback()
        print(f"\nErro ao atualizar cliente: {erro}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_cliente(cpf):
    """[DELETE] Remove o papel de cliente; só remove pessoa se não for colaborador."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    nome_cliente = "desconhecido"
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT p.id_pessoa, p.nome
            FROM aura_motors.cliente c
            JOIN aura_motors.pessoa p ON c.id_cliente = p.id_pessoa
            WHERE p.cpf = ?;
        ''', (cpf.strip(),))
        cliente = cursor.fetchone()
        if not cliente:
            print(f"\nAviso: Nenhum cliente encontrado com CPF {cpf}.")
            return False

        id_pessoa, nome_cliente = cliente[0], cliente[1]

        cursor.execute('DELETE FROM aura_motors.cliente WHERE id_cliente = ?;', (id_pessoa,))
        _limpar_pessoa_orfa(cursor, id_pessoa)

        conexao.commit()
        print(f"\nSucesso: O cliente '{nome_cliente}' foi removido do sistema!")
        return True
    except pyodbc.IntegrityError:
        conexao.rollback()
        print(
            f"\nErro de integridade: não foi possível remover "
            f"o cliente '{nome_cliente}' devido a vendas ou test-drives relacionados."
        )
        return False
    except Exception as erro:
        conexao.rollback()
        print(f"\nErro inesperado ao remover o cliente: {erro}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# COLABORADORES (Especialização de pessoa + Cargo 3NF/BCNF)
# =============================================================================

def listar_colaboradores():
    """[JOIN] Lista colaboradores com dados da superclasse pessoa e do cargo (3NF)."""
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT
                col.id_colaborador,
                p.nome,
                p.cpf,
                cg.id_cargo,
                cg.nome_cargo AS cargo,
                cg.comissao_percentual
            FROM aura_motors.colaborador col
            JOIN aura_motors.pessoa p ON col.id_colaborador = p.id_pessoa
            JOIN aura_motors.cargo cg ON col.id_cargo = cg.id_cargo
            ORDER BY col.id_colaborador;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as erro:
        print(f"Erro ao listar colaboradores: {erro}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def adicionar_colaborador(nome, cpf, id_cargo):
    """[INSERT normalizado] Cria/reutiliza pessoa e vincula como colaborador com cargo."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        id_pessoa = _obter_ou_criar_pessoa(cursor, nome.strip(), cpf.strip())

        cursor.execute('''
            INSERT INTO aura_motors.colaborador (id_colaborador, id_cargo)
            VALUES (?, ?);
        ''', (id_pessoa, int(id_cargo)))

        conexao.commit()
        print(f"\nSucesso: colaborador '{nome}' adicionado ao sistema!")
        return True
    except Exception as erro:
        conexao.rollback()
        print(f"\nErro ao registrar colaborador: {erro}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def atualizar_colaborador(cpf, nome=None, id_cargo=None):
    """[UPDATE normalizado] Atualiza nome (pessoa) e/ou cargo (colaborador)."""
    if nome is None and id_cargo is None:
        print("\nAviso: nenhum campo informado para atualizar.")
        return False

    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT col.id_colaborador
            FROM aura_motors.colaborador col
            JOIN aura_motors.pessoa p ON col.id_colaborador = p.id_pessoa
            WHERE p.cpf = ?;
        ''', (cpf.strip(),))
        row = cursor.fetchone()
        if not row:
            conexao.rollback()
            print(f"\nAviso: Nenhum colaborador encontrado com CPF {cpf}.")
            return False

        id_colaborador = row[0]

        if nome is not None and nome.strip():
            cursor.execute(
                'UPDATE aura_motors.pessoa SET nome = ? WHERE id_pessoa = ?;',
                (nome.strip(), id_colaborador)
            )
        if id_cargo is not None:
            cursor.execute(
                'UPDATE aura_motors.colaborador SET id_cargo = ? WHERE id_colaborador = ?;',
                (int(id_cargo), id_colaborador)
            )

        conexao.commit()
        print(f"\nSucesso: colaborador com CPF {cpf} atualizado!")
        return True
    except Exception as erro:
        conexao.rollback()
        print(f"\nErro ao atualizar colaborador: {erro}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_colaborador(cpf):
    """[DELETE] Remove o papel de colaborador; só apaga pessoa se não for cliente."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    nome_colaborador = "desconhecido"
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT p.id_pessoa, p.nome
            FROM aura_motors.colaborador col
            JOIN aura_motors.pessoa p ON col.id_colaborador = p.id_pessoa
            WHERE p.cpf = ?;
        ''', (cpf.strip(),))
        colaborador = cursor.fetchone()
        if not colaborador:
            print(f"\nAviso: Nenhum colaborador encontrado com CPF {cpf}.")
            return False

        id_pessoa, nome_colaborador = colaborador[0], colaborador[1]

        cursor.execute('DELETE FROM aura_motors.colaborador WHERE id_colaborador = ?;', (id_pessoa,))
        _limpar_pessoa_orfa(cursor, id_pessoa)

        conexao.commit()
        print(f"\nSucesso: O colaborador '{nome_colaborador}' foi removido do sistema!")
        return True
    except pyodbc.IntegrityError:
        conexao.rollback()
        print(
            f"\nErro de integridade: não foi possível remover "
            f"o colaborador '{nome_colaborador}' devido a vendas ou test-drives relacionados."
        )
        return False
    except Exception as erro:
        conexao.rollback()
        print(f"\nErro inesperado ao remover o colaborador: {erro}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


# =============================================================================
# CARGOS (3NF/BCNF) E TELEFONES MULTIVALORADOS (1NF/4NF)
# =============================================================================

def listar_cargos():
    """[SELECT] Lista cargos normalizados e suas taxas de comissão."""
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT id_cargo, nome_cargo, comissao_percentual
            FROM aura_motors.cargo
            ORDER BY id_cargo;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as erro:
        print(f"Erro ao listar cargos: {erro}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def adicionar_cargo(nome_cargo, comissao_percentual=2.00):
    """[INSERT] Cadastra um novo cargo com percentual de comissão."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            INSERT INTO aura_motors.cargo (nome_cargo, comissao_percentual)
            VALUES (?, ?);
        ''', (nome_cargo.strip(), float(comissao_percentual)))
        conexao.commit()
        return True
    except Exception as erro:
        conexao.rollback()
        print(f"Erro ao cadastrar cargo: {erro}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def listar_telefones_pessoa(cpf):
    """[SELECT - 1NF/4NF] Lista todos os telefones de uma pessoa pelo CPF."""
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT p.nome, p.cpf, pt.telefone, pt.tipo
            FROM aura_motors.pessoa p
            JOIN aura_motors.pessoa_telefone pt ON p.id_pessoa = pt.id_pessoa
            WHERE p.cpf = ?
            ORDER BY pt.tipo, pt.telefone;
        ''', (cpf.strip(),))
        return _linhas_como_dict(cursor)
    except Exception as erro:
        print(f"Erro ao listar telefones: {erro}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def adicionar_telefone_pessoa(cpf, telefone, tipo='Celular'):
    """[INSERT - 1NF/4NF] Adiciona um telefone extra a uma pessoa existente."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('SELECT id_pessoa FROM aura_motors.pessoa WHERE cpf = ?;', (cpf.strip(),))
        row = cursor.fetchone()
        if not row:
            return False

        cursor.execute('''
            INSERT INTO aura_motors.pessoa_telefone (id_pessoa, telefone, tipo)
            VALUES (?, ?, ?)
            ON CONFLICT DO NOTHING;
        ''', (row[0], telefone.strip(), (tipo or 'Celular').strip()))
        conexao.commit()
        return True
    except Exception as erro:
        conexao.rollback()
        print(f"Erro ao adicionar telefone: {erro}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def remover_telefone_pessoa(cpf, telefone):
    """[DELETE - 1NF/4NF] Remove um telefone específico de uma pessoa."""
    conexao = abrir_conexao()
    if not conexao:
        return False

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            DELETE FROM aura_motors.pessoa_telefone pt
            USING aura_motors.pessoa p
            WHERE pt.id_pessoa = p.id_pessoa
              AND p.cpf = ?
              AND pt.telefone = ?;
        ''', (cpf.strip(), telefone.strip()))
        conexao.commit()
        return cursor.rowcount > 0
    except Exception as erro:
        conexao.rollback()
        print(f"Erro ao remover telefone: {erro}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()


def listar_pessoas_cliente_e_colaborador():
    """[INTERSECT - Cap. 6 Especialização Sobreposta] Retorna pessoas que são
    simultaneamente Clientes e Colaboradores da Aura Motors.
    """
    conexao = abrir_conexao()
    if not conexao:
        return []

    cursor = None
    try:
        cursor = conexao.cursor()
        cursor.execute('''
            SELECT p.id_pessoa, p.nome, p.cpf
            FROM aura_motors.pessoa p
            JOIN aura_motors.cliente c ON p.id_pessoa = c.id_cliente
            INTERSECT
            SELECT p.id_pessoa, p.nome, p.cpf
            FROM aura_motors.pessoa p
            JOIN aura_motors.colaborador col ON p.id_pessoa = col.id_colaborador
            ORDER BY id_pessoa;
        ''')
        return _linhas_como_dict(cursor)
    except Exception as erro:
        print(f"Erro ao buscar interseção cliente/colaborador: {erro}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        conexao.close()
