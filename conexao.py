import platform
import pyodbc

def abrir_conexao():
    driver = "PostgreSQL Unicode(x64)" if platform.system() == "Windows" else "PostgreSQL Unicode"
    try:
        dados_conexao = (
            f"Driver={{{driver}}};"
            "Server=localhost;"
            "Port=5432;"
            "Database=postgres;"
            "UID=postgres;"
            "PWD=151107;"
        )
        return pyodbc.connect(dados_conexao)
    except Exception as e:
        print(f"Erro na conexão com o banco: {e}")
        return None