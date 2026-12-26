"""
Módulo de inicialização do banco de dados SQLite.
"""

import os
import sqlite3
from contextlib import contextmanager

# Caminho do banco de dados (variável global mutável para testes)
DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "rifas.db"
)


def get_connection(db_path=None):
    """Retorna uma conexão com o banco de dados"""
    path = db_path or DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_db(db_path=None):
    """Context manager para transações automáticas"""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path=None):
    """Inicializa o banco de dados criando as tabelas se não existirem"""
    path = db_path or DB_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)

    with get_db(path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS rifas (
                id TEXT PRIMARY KEY,
                nome TEXT NOT NULL,
                descricao TEXT,
                custo_item REAL NOT NULL,
                preco_unitario REAL NOT NULL,
                minimo INTEGER NOT NULL,
                maximo INTEGER NOT NULL,
                data_criacao TEXT NOT NULL,
                data_fim_vendas TEXT,
                data_sorteio TEXT,
                status TEXT NOT NULL DEFAULT 'ativa',
                encerrada_em TEXT,
                total_vendidos INTEGER DEFAULT 0,
                total_arrecadado REAL DEFAULT 0,
                editada_em TEXT
            );

            CREATE TABLE IF NOT EXISTS compradores (
                id TEXT PRIMARY KEY,
                nome TEXT NOT NULL,
                telefone TEXT NOT NULL,
                email TEXT,
                rifa_id TEXT NOT NULL,
                cadastrado_em TEXT NOT NULL,
                FOREIGN KEY (rifa_id) REFERENCES rifas(id)
            );

            CREATE TABLE IF NOT EXISTS numeros_vendidos (
                numero INTEGER NOT NULL,
                rifa_id TEXT NOT NULL,
                comprador_id TEXT,
                vendido_em TEXT NOT NULL,
                PRIMARY KEY (numero, rifa_id),
                FOREIGN KEY (rifa_id) REFERENCES rifas(id),
                FOREIGN KEY (comprador_id) REFERENCES compradores(id)
            );

            CREATE TABLE IF NOT EXISTS vencedores (
                rifa_id TEXT PRIMARY KEY,
                numero INTEGER NOT NULL,
                comprador_id TEXT,
                sorteado_em TEXT NOT NULL,
                nome_exibido TEXT NOT NULL,
                telefone_exibido TEXT NOT NULL,
                FOREIGN KEY (rifa_id) REFERENCES rifas(id)
            );

            CREATE TABLE IF NOT EXISTS config (
                chave TEXT PRIMARY KEY,
                valor TEXT NOT NULL
            );
        """
        )


# Inicializa o banco ao importar
init_db()
