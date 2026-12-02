import os
import platform
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import pyodbc


def _carregar_env():
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
    for linha in env_path.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip().strip('"').strip("'"))


_carregar_env()


def _parametros_banco():
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        parsed = urlparse(database_url)
        query = parse_qs(parsed.query)
        return {
            "host": parsed.hostname or "localhost",
            "port": str(parsed.port or 5432),
            "database": parsed.path.lstrip("/") or "postgres",
            "user": unquote(parsed.username or "postgres"),
            "password": unquote(parsed.password or ""),
            "sslmode": query.get("sslmode", [os.getenv("DB_SSLMODE", "prefer")])[0],
        }

    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": os.getenv("DB_PORT", "5432"),
        "database": os.getenv("DB_NAME", "postgres"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", ""),
        "sslmode": os.getenv("DB_SSLMODE", "prefer"),
    }


def abrir_conexao():
    driver = "PostgreSQL Unicode(x64)" if platform.system() == "Windows" else "PostgreSQL Unicode"
    cfg = _parametros_banco()
    try:
        dados_conexao = (
            f"Driver={{{driver}}};"
            f"Server={cfg['host']};"
            f"Port={cfg['port']};"
            f"Database={cfg['database']};"
            f"UID={cfg['user']};"
            f"PWD={cfg['password']};"
            f"SSLMode={cfg['sslmode']};"
        )
        return pyodbc.connect(dados_conexao)
    except Exception as e:
        print(f"Erro na conexão com o banco: {e}")
        return None
