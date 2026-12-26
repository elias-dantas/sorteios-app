#!/usr/bin/env python3
"""
Script de migração de JSON para SQLite.
Executa automaticamente na primeira vez que o app inicia.
"""
import os
import json
import sys
from datetime import datetime

# Adiciona o diretório raiz ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import init_db, get_db, DB_PATH  # noqa: E402

JSON_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "rifas.json"
)
BACKUP_PATH = JSON_PATH + ".bak"


def migrar():
    """Migra dados do JSON para SQLite"""
    if not os.path.exists(JSON_PATH):
        print("✅ Nenhum arquivo JSON encontrado. Pulando migração.")
        return False

    print(f"📦 Migrando {JSON_PATH} → {DB_PATH}...")

    # Lê o JSON
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        dados = json.load(f)

    rifa_ativa = dados.get("rifa_ativa")
    historico = dados.get("historico", [])

    if not rifa_ativa and not historico:
        print("✅ Arquivo JSON vazio. Pulando migração.")
        return False

    # Inicializa o banco
    init_db()

    with get_db() as conn:
        # Migra rifa ativa
        if rifa_ativa:
            _migrar_rifa(conn, rifa_ativa)
            conn.execute(
                "INSERT OR REPLACE INTO config (chave, valor) VALUES ('rifa_ativa_id', ?)",
                (rifa_ativa["id"],),
            )
            print(f"  ✅ Rifa ativa migrada: {rifa_ativa['nome']}")

        # Migra histórico
        for rifa in historico:
            _migrar_rifa(conn, rifa)
            print(f"  ✅ Rifa histórica migrada: {rifa['nome']}")

    # Faz backup do JSON
    if os.path.exists(BACKUP_PATH):
        os.remove(BACKUP_PATH)
    os.rename(JSON_PATH, BACKUP_PATH)

    print(f"✅ Migração concluída! Backup em {BACKUP_PATH}")
    return True


def _migrar_rifa(conn, rifa):
    """Migra uma rifa individual"""
    # Insere a rifa
    conn.execute(
        """
        INSERT OR REPLACE INTO rifas
            (id, nome, descricao, custo_item, preco_unitario, minimo, maximo,
             data_criacao, data_fim_vendas, data_sorteio, status, encerrada_em,
             total_vendidos, total_arrecadado)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            rifa["id"],
            rifa["nome"],
            rifa.get("descricao", ""),
            rifa["custo_item"],
            rifa["preco_unitario"],
            rifa["minimo"],
            rifa["maximo"],
            rifa["data_criacao"],
            rifa.get("data_fim_vendas", ""),
            rifa.get("data_sorteio", ""),
            rifa["status"],
            rifa.get("encerrada_em"),
            rifa.get("total_vendidos", 0),
            rifa.get("total_arrecadado", 0),
        ),
    )

    # Migra compradores
    for cid, comprador in rifa.get("compradores", {}).items():
        conn.execute(
            """
            INSERT OR REPLACE INTO compradores (id, nome, telefone, email, rifa_id, cadastrado_em)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                comprador["nome"],
                comprador["telefone"],
                comprador.get("email", ""),
                rifa["id"],
                comprador.get("cadastrado_em", datetime.now().isoformat()),
            ),
        )

    # Migra números vendidos
    for num_str, venda in rifa.get("numeros", {}).items():
        conn.execute(
            """
            INSERT OR REPLACE INTO numeros_vendidos (numero, rifa_id, comprador_id, vendido_em)
            VALUES (?, ?, ?, ?)
            """,
            (
                int(num_str),
                rifa["id"],
                venda.get("comprador_id"),
                venda.get("vendido_em", datetime.now().isoformat()),
            ),
        )

    # Migra vencedor
    if rifa.get("vencedor"):
        v = rifa["vencedor"]
        conn.execute(
            """
            INSERT OR REPLACE INTO vencedores
                (rifa_id, numero, comprador_id, sorteado_em, nome_exibido, telefone_exibido)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                rifa["id"],
                v["numero"],
                v.get("comprador_id"),
                v["sorteado_em"],
                v["nome_exibido"],
                v["telefone_exibido"],
            ),
        )


if __name__ == "__main__":
    migrar()
