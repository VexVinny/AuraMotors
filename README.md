# Aura Motors — Aplicação Python + Banco de Dados

Este repositório contém a aplicação em Python integrada ao banco de dados PostgreSQL por meio de ODBC (Open Database Connectivity), desenvolvida para a disciplina de Banco de Dados (3º período de Ciência da Computação).

## Como executar

### Pré-requisitos
- Python 3
- PostgreSQL (porta padrão `5432`)
- Driver ODBC do PostgreSQL (`psqlODBC`: `PostgreSQL Unicode(x64)` no Windows ou `PostgreSQL Unicode` no Linux)

### 1. Instalar dependências
```bash
pip install django pyodbc
```

### 2. Configurar o banco de dados
1. Verifique ou ajuste os dados de conexão (`Server`, `Port`, `Database`, `UID`, `PWD`) no arquivo `conexao.py`.
2. Crie o esquema `aura_motors` e carregue os dados iniciais executando `schema.sql`:
```bash
psql -U postgres -d postgres -f schema.sql
```

### 3. Rodar a aplicação

**Interface Web (Django):**
```bash
python manage.py migrate
python manage.py runserver
```
Acesse `http://127.0.0.1:8000/` no navegador.

**Modo Terminal (CLI):**
```bash
python main.py
```
