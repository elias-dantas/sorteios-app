"""
Modelos e operações do banco de dados para o sistema de rifas.
"""

from datetime import datetime
from db import get_db


# ============================================================
#  RIFAS
# ============================================================


def criar_rifa(dados):
    """Cria uma nova rifa no banco"""
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO rifas (id, nome, descricao, custo_item, preco_unitario,
                minimo, maximo, data_criacao, data_fim_vendas, data_sorteio, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ativa')
            """,
            (
                dados["id"],
                dados["nome"],
                dados.get("descricao", ""),
                dados["custo_item"],
                dados["preco_unitario"],
                dados["minimo"],
                dados["maximo"],
                dados["data_criacao"],
                dados.get("data_fim_vendas", ""),
                dados.get("data_sorteio", ""),
            ),
        )
        return dados["id"]


def obter_rifa_ativa():
    """Retorna a rifa ativa (se existir)"""
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT r.* FROM rifas r
            INNER JOIN config c ON c.chave = 'rifa_ativa_id' AND c.valor = r.id
            WHERE r.status = 'ativa'
            LIMIT 1
            """
        ).fetchone()

        if not row:
            return None

        rifa = dict(row)
        rifa["compradores"] = obter_compradores(rifa["id"])
        rifa["numeros"] = obter_numeros_vendidos(rifa["id"])
        rifa["vencedor"] = obter_vencedor(rifa["id"])
        return rifa


def obter_rifa_por_id(rifa_id):
    """Retorna uma rifa específica pelo ID"""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM rifas WHERE id = ?", (rifa_id,)).fetchone()
        if not row:
            return None
        rifa = dict(row)
        rifa["compradores"] = obter_compradores(rifa["id"])
        rifa["numeros"] = obter_numeros_vendidos(rifa["id"])
        rifa["vencedor"] = obter_vencedor(rifa["id"])
        return rifa


def obter_historico():
    """Retorna todas as rifas encerradas"""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM rifas WHERE status = 'encerrada' ORDER BY encerrada_em DESC"
        ).fetchall()

        rifas = []
        for row in rows:
            rifa = dict(row)
            rifa["compradores"] = obter_compradores(rifa["id"])
            rifa["numeros"] = obter_numeros_vendidos(rifa["id"])
            rifa["vencedor"] = obter_vencedor(rifa["id"])
            rifas.append(rifa)
        return rifas


def atualizar_rifa(rifa_id, dados):
    """Atualiza os dados de uma rifa"""
    with get_db() as conn:
        conn.execute(
            """
            UPDATE rifas
            SET nome=?, descricao=?, custo_item=?, preco_unitario=?,
                minimo=?, maximo=?, data_fim_vendas=?, data_sorteio=?, editada_em=?
            WHERE id=?
            """,
            (
                dados["nome"],
                dados.get("descricao", ""),
                dados["custo_item"],
                dados["preco_unitario"],
                dados["minimo"],
                dados["maximo"],
                dados.get("data_fim_vendas", ""),
                dados.get("data_sorteio", ""),
                datetime.now().isoformat(),
                rifa_id,
            ),
        )


def encerrar_rifa(rifa_id):
    """
    Marca uma rifa como encerrada e retorna os totais calculados.
    Retorna dict com 'total_vendidos' e 'total_arrecadado'.
    """
    with get_db() as conn:
        vendidos = conn.execute(
            "SELECT COUNT(*) as total FROM numeros_vendidos WHERE rifa_id=?", (rifa_id,)
        ).fetchone()["total"]

        preco = conn.execute("SELECT preco_unitario FROM rifas WHERE id=?", (rifa_id,)).fetchone()[
            "preco_unitario"
        ]

        total_arrecadado = vendidos * preco

        conn.execute(
            """
            UPDATE rifas
            SET status='encerrada', encerrada_em=?, total_vendidos=?, total_arrecadado=?
            WHERE id=?
            """,
            (datetime.now().isoformat(), vendidos, total_arrecadado, rifa_id),
        )

        # Remove da config de ativa
        conn.execute("DELETE FROM config WHERE chave='rifa_ativa_id'")

        return {"total_vendidos": vendidos, "total_arrecadado": total_arrecadado}


def excluir_rifa(rifa_id):
    """Exclui permanentemente uma rifa e todos os dados relacionados"""
    with get_db() as conn:
        conn.execute("DELETE FROM vencedores WHERE rifa_id=?", (rifa_id,))
        conn.execute("DELETE FROM numeros_vendidos WHERE rifa_id=?", (rifa_id,))
        conn.execute("DELETE FROM compradores WHERE rifa_id=?", (rifa_id,))
        conn.execute("DELETE FROM rifas WHERE id=?", (rifa_id,))
        conn.execute("DELETE FROM config WHERE chave='rifa_ativa_id' AND valor=?", (rifa_id,))


def definir_rifa_ativa(rifa_id):
    """Define qual rifa está ativa"""
    with get_db() as conn:
        conn.execute("DELETE FROM config WHERE chave='rifa_ativa_id'")
        if rifa_id:
            conn.execute(
                "INSERT INTO config (chave, valor) VALUES ('rifa_ativa_id', ?)", (rifa_id,)
            )


# ============================================================
#  COMPRADORES
# ============================================================


def cadastrar_comprador(dados):
    """Cadastra um novo comprador"""
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO compradores (id, nome, telefone, email, rifa_id, cadastrado_em)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                dados["id"],
                dados["nome"],
                dados["telefone"],
                dados.get("email", ""),
                dados["rifa_id"],
                datetime.now().isoformat(),
            ),
        )
        return dados["id"]


def obter_compradores(rifa_id):
    """Retorna todos os compradores de uma rifa"""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM compradores WHERE rifa_id=?", (rifa_id,)).fetchall()
        return {row["id"]: dict(row) for row in rows}


def obter_comprador(comprador_id):
    """Retorna um comprador específico"""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM compradores WHERE id=?", (comprador_id,)).fetchone()
        return dict(row) if row else None


# ============================================================
#  NÚMEROS VENDIDOS
# ============================================================


def vender_numero(dados):
    """Registra a venda de um número"""
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO numeros_vendidos (numero, rifa_id, comprador_id, vendido_em)
            VALUES (?, ?, ?, ?)
            """,
            (
                dados["numero"],
                dados["rifa_id"],
                dados.get("comprador_id"),
                datetime.now().isoformat(),
            ),
        )


def obter_numeros_vendidos(rifa_id):
    """Retorna todos os números vendidos de uma rifa"""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM numeros_vendidos WHERE rifa_id=?", (rifa_id,)).fetchall()
        return {str(row["numero"]): dict(row) for row in rows}


def liberar_numero(rifa_id, numero):
    """Libera um número vendido"""
    with get_db() as conn:
        conn.execute("DELETE FROM numeros_vendidos WHERE rifa_id=? AND numero=?", (rifa_id, numero))


def numero_ja_vendido(rifa_id, numero):
    """Verifica se um número já foi vendido"""
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as total FROM numeros_vendidos WHERE rifa_id=? AND numero=?",
            (rifa_id, numero),
        ).fetchone()
        return row["total"] > 0


# ============================================================
#  VENCEDORES
# ============================================================


def registrar_vencedor(dados):
    """Registra o vencedor de uma rifa"""
    with get_db() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO vencedores
                (rifa_id, numero, comprador_id, sorteado_em, nome_exibido, telefone_exibido)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                dados["rifa_id"],
                dados["numero"],
                dados.get("comprador_id"),
                dados["sorteado_em"],
                dados["nome_exibido"],
                dados["telefone_exibido"],
            ),
        )


def obter_vencedor(rifa_id):
    """Retorna o vencedor de uma rifa"""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM vencedores WHERE rifa_id=?", (rifa_id,)).fetchone()
        return dict(row) if row else None
