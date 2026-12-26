"""
Sistema de Sorteios - Aplicação Flask
"""

import os
import random
import uuid
import hashlib
import secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash

from db import models as db_models
from db.migrate import migrar

app = Flask(__name__)

# Executa migração JSON → SQLite na inicialização
migrar()

# ========== SEGURANÇA / SESSÃO ==========
app.secret_key = os.environ.get("FLASK_SECRET_KEY", secrets.token_hex(32))
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=24)

# Caminho do arquivo de hash da senha (precedência sobre variável de ambiente)
ADMIN_HASH_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", ".admin_hash")


def _ler_admin_hash():
    """Lê o hash admin do arquivo (se existir) ou da variável de ambiente"""
    if os.path.exists(ADMIN_HASH_PATH):
        with open(ADMIN_HASH_PATH, "r") as f:
            return f.read().strip()
    senha_padrao = os.environ.get("RIFA_ADMIN_SENHA", "admin123")
    return hashlib.sha256(senha_padrao.encode("utf-8")).hexdigest()


def _salvar_admin_hash(hash_senha):
    """Salva o hash da senha no arquivo de configuração"""
    os.makedirs(os.path.dirname(ADMIN_HASH_PATH), exist_ok=True)
    with open(ADMIN_HASH_PATH, "w") as f:
        f.write(hash_senha)


ADMIN_HASH = _ler_admin_hash()


def _hash_senha(senha):
    """Gera hash SHA-256 de uma senha"""
    return hashlib.sha256(senha.encode("utf-8")).hexdigest()


def login_required(f):
    """Decorator que protege rotas administrativas da rifa"""

    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin_autenticado"):
            if request.is_json:
                return jsonify({"erro": "Autenticação necessária"}), 401
            return redirect(url_for("admin_login", proxima=request.url))
        return f(*args, **kwargs)

    return decorated


# ========== VERSIONAMENTO ==========
def get_version():
    try:
        version_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "VERSION")
        with open(version_file, "r") as f:
            return f.read().strip()
    except (FileNotFoundError, OSError):
        return "1.0.0"


@app.context_processor
def inject_version():
    """Disponibiliza apenas a versão para os templates"""
    return {"app_version": get_version()}


@app.context_processor
def inject_admin_status():
    """Disponibiliza status de autenticação para os templates"""
    return {"admin_autenticado": session.get("admin_autenticado", False)}


# ========== ESTADO DO BINGO ==========
jogo_bingo_atual = {"numeros_sorteados": [], "ativo": False}


# ========== ANONIMIZAÇÃO ==========
def _anonimizar_nome(nome_completo):
    """
    Anonimiza nome: 'João Carlos Silva' -> 'João C. S****a'
    'Maria Santos' -> 'Maria S****s'
    """
    partes = nome_completo.strip().split()
    if len(partes) == 1:
        # Apenas primeiro nome
        n = partes[0]
        return f"{n[0]}{'*' * (len(n) - 2)}{n[-1]}" if len(n) > 2 else n

    primeiro = partes[0]
    sobrenome = partes[-1]

    if len(partes) == 2:
        # Nome + sobrenome
        s = sobrenome
        sob_anon = f"{s[0]}{'*' * max(4, len(s) - 2)}{s[-1]}" if len(s) > 3 else s
        return f"{primeiro} {sob_anon}"

    # Nome + meio + sobrenome
    meio = partes[1][0].upper()
    s = sobrenome
    sob_anon = f"{s[0]}{'*' * max(4, len(s) - 2)}{s[-1]}" if len(s) > 3 else s
    return f"{primeiro} {meio}. {sob_anon}"


def _anonimizar_telefone(telefone):
    """
    Anonimiza telefone: '11999999999' -> '(11) 9999-xxxx'
    Aceita formatos variados e normaliza.
    """
    # Remove caracteres não numéricos
    nums = "".join(c for c in telefone if c.isdigit())
    if len(nums) < 8:
        return "****"

    # Pega os últimos dígitos como número principal
    if len(nums) >= 11:
        ddd = nums[-11:-9]
        principal = nums[-9:-5]
    elif len(nums) >= 10:
        ddd = nums[-10:-8]
        principal = nums[-8:-4]
    else:
        ddd = "00"
        principal = nums[-8:-4] if len(nums) >= 8 else nums

    return f"({ddd}) {principal}-xxxx"


# ========== ROTAS DE AUTENTICAÇÃO ==========
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    """Página de login administrativo"""
    proxima = request.args.get("proxima", url_for("index"))

    if request.method == "POST":
        senha = request.form.get("senha", "")
        if _hash_senha(senha) == ADMIN_HASH:
            session["admin_autenticado"] = True
            session.permanent = True
            flash("Login realizado com sucesso!", "ok")
            return redirect(proxima)
        flash("Senha incorreta.", "erro")

    return render_template("login.html", proxima=proxima)


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    """Encerra a sessão administrativa"""
    session.pop("admin_autenticado", None)
    flash("Sessão encerrada.", "ok")
    return redirect(url_for("index"))


@app.route("/admin/alterar-senha", methods=["POST"])
@login_required
def admin_alterar_senha():
    """Permite ao admin alterar a senha"""
    global ADMIN_HASH
    try:
        dados = request.json
        senha_atual = dados.get("senha_atual", "")
        senha_nova = dados.get("senha_nova", "")
        confirmar_nova = dados.get("confirmar_nova", "")

        if not senha_atual or not senha_nova or not confirmar_nova:
            return jsonify({"erro": "Todos os campos são obrigatórios"}), 400

        if _hash_senha(senha_atual) != ADMIN_HASH:
            return jsonify({"erro": "Senha atual incorreta"}), 400

        if senha_nova != confirmar_nova:
            return jsonify({"erro": "As senhas novas não coincidem"}), 400

        if len(senha_nova) < 6:
            return jsonify({"erro": "A nova senha deve ter pelo menos 6 caracteres"}), 400

        # Salva o novo hash
        novo_hash = _hash_senha(senha_nova)
        _salvar_admin_hash(novo_hash)
        ADMIN_HASH = novo_hash

        return jsonify({"sucesso": True, "mensagem": "Senha alterada com sucesso"})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


# ========== ROTAS PRINCIPAIS ==========
@app.route("/")
def index():
    return render_template("index.html")


# ========== SORTEIO DE NÚMEROS ==========
@app.route("/sortear/numero", methods=["POST"])
def sortear_numero():
    try:
        dados = request.json
        minimo = int(dados.get("minimo", 1))
        maximo = int(dados.get("maximo", 100))
        quantidade = int(dados.get("quantidade", 1))
        permitir_repeticao = dados.get("permitir_repeticao", False)

        if minimo >= maximo:
            return jsonify({"erro": "Valor mínimo deve ser menor que o máximo"}), 400

        resultados = []
        numeros_disponiveis = list(range(minimo, maximo + 1))

        for _ in range(quantidade):
            if not numeros_disponiveis:
                break
            numero = random.choice(numeros_disponiveis)
            resultados.append(numero)
            if not permitir_repeticao:
                numeros_disponiveis.remove(numero)

        return jsonify(
            {
                "sucesso": True,
                "tipo": "numero",
                "resultado": resultados[0] if quantidade == 1 else resultados,
            }
        )
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


# ========== SORTEIO DE NOMES ==========
@app.route("/sortear/nomes", methods=["POST"])
def sortear_nomes():
    try:
        dados = request.json
        nomes_str = dados.get("nomes", "")
        quantidade = int(dados.get("quantidade", 1))
        permitir_repeticao = dados.get("permitir_repeticao", False)

        nomes = [n.strip() for n in nomes_str.split("\n") if n.strip()]

        if not nomes:
            return jsonify({"erro": "Lista de nomes vazia"}), 400

        resultados = []
        nomes_disponiveis = nomes.copy()

        for _ in range(quantidade):
            if not nomes_disponiveis:
                break
            nome_escolhido = random.choice(nomes_disponiveis)

            if " - " in nome_escolhido:
                partes = nome_escolhido.split(" - ", 1)
                nome = partes[0].strip()
                telefone = partes[1].strip()
            else:
                nome = nome_escolhido
                telefone = None

            resultados.append({"nome": nome, "telefone": telefone})

            if not permitir_repeticao:
                nomes_disponiveis.remove(nome_escolhido)

        return jsonify(
            {
                "sucesso": True,
                "tipo": "nomes",
                "resultado": resultados[0] if quantidade == 1 else resultados,
            }
        )
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


# ========== SORTEIO DE CORES ==========
@app.route("/sortear/cores", methods=["POST"])
def sortear_cores():
    try:
        dados = request.json
        modo = dados.get("modo", "predefinidas")
        quantidade = int(dados.get("quantidade", 1))
        cores_custom = dados.get("cores_custom", [])

        cores_predefinidas = [
            {"nome": "Vermelho", "hex": "#FF0000"},
            {"nome": "Verde", "hex": "#00FF00"},
            {"nome": "Azul", "hex": "#0000FF"},
            {"nome": "Amarelo", "hex": "#FFFF00"},
            {"nome": "Roxo", "hex": "#800080"},
            {"nome": "Laranja", "hex": "#FFA500"},
            {"nome": "Rosa", "hex": "#FFC0CB"},
            {"nome": "Ciano", "hex": "#00FFFF"},
            {"nome": "Magenta", "hex": "#FF00FF"},
            {"nome": "Marrom", "hex": "#A52A2A"},
            {"nome": "Preto", "hex": "#000000"},
            {"nome": "Branco", "hex": "#FFFFFF"},
            {"nome": "Cinza", "hex": "#808080"},
        ]

        resultados = []

        for _ in range(quantidade):
            if modo == "predefinidas":
                cor = random.choice(cores_predefinidas)
                resultados.append(cor)
            elif modo == "rgb":
                r = random.randint(0, 255)
                g = random.randint(0, 255)
                b = random.randint(0, 255)
                hex_cor = f"#{r:02x}{g:02x}{b:02x}".upper()
                resultados.append({"nome": "RGB Aleatório", "hex": hex_cor})
            elif modo == "custom" and cores_custom:
                cor_hex = random.choice(cores_custom)
                resultados.append({"nome": cor_hex, "hex": cor_hex})
            else:
                cor = random.choice(cores_predefinidas)
                resultados.append(cor)

        return jsonify(
            {
                "sucesso": True,
                "tipo": "cores",
                "resultado": resultados[0] if quantidade == 1 else resultados,
            }
        )
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


# ========== SORTEIO DE DADOS ==========
@app.route("/sortear/dados", methods=["POST"])
def sortear_dados():
    try:
        dados = request.json
        tipo_dado = dados.get("tipo_dado", "d6")
        quantidade = int(dados.get("quantidade", 1))

        faces = {"d4": 4, "d6": 6, "d8": 8, "d10": 10, "d12": 12, "d20": 20, "d100": 100}

        if tipo_dado not in faces:
            return jsonify({"erro": "Tipo de dado inválido"}), 400

        # Validação de quantidade de dados
        if quantidade < 1 or quantidade > 10:
            return jsonify({"erro": "Quantidade deve ser entre 1 e 10"}), 400

        num_faces = faces[tipo_dado]
        valores = [random.randint(1, num_faces) for _ in range(quantidade)]
        soma = sum(valores)

        return jsonify(
            {"sucesso": True, "tipo": "dados", "resultado": {"valores": valores, "soma": soma}}
        )
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


# ========== BINGO ==========
@app.route("/bingo/iniciar", methods=["POST"])
def bingo_iniciar():
    global jogo_bingo_atual
    jogo_bingo_atual = {"numeros_sorteados": [], "ativo": True}
    return jsonify({"sucesso": True, "mensagem": "Bingo iniciado!"})


@app.route("/bingo/sortear", methods=["POST"])
def bingo_sortear():
    global jogo_bingo_atual

    if not jogo_bingo_atual.get("ativo"):
        return jsonify({"erro": "Bingo não está ativo"}), 400

    numeros_sorteados = jogo_bingo_atual["numeros_sorteados"]

    if len(numeros_sorteados) >= 75:
        jogo_bingo_atual["ativo"] = False
        return jsonify({"erro": "Todos os números sorteados!"}), 400

    numeros_disponiveis = [n for n in range(1, 76) if n not in numeros_sorteados]
    numero_sorteado = random.choice(numeros_disponiveis)
    numeros_sorteados.append(numero_sorteado)

    if numero_sorteado <= 15:
        letra = "B"
    elif numero_sorteado <= 30:
        letra = "I"
    elif numero_sorteado <= 45:
        letra = "N"
    elif numero_sorteado <= 60:
        letra = "G"
    else:
        letra = "O"

    return jsonify(
        {
            "sucesso": True,
            "resultado": {
                "numero": numero_sorteado,
                "letra": letra,
                "total_sorteados": len(numeros_sorteados),
                "fim": len(numeros_sorteados) >= 75,
            },
        }
    )


@app.route("/bingo/gerar-cartelas", methods=["POST"])
def bingo_gerar_cartelas():
    try:
        dados = request.json
        quantidade = int(dados.get("quantidade", 1))

        # Validação de quantidade de cartelas
        if quantidade < 1 or quantidade > 10:
            return jsonify({"erro": "Quantidade deve ser entre 1 e 10"}), 400

        cartelas = []
        for _ in range(quantidade):
            cartela = {
                "B": random.sample(range(1, 16), 5),
                "I": random.sample(range(16, 31), 5),
                "N": random.sample(range(31, 46), 4),
                "G": random.sample(range(46, 61), 5),
                "O": random.sample(range(61, 76), 5),
            }
            cartelas.append(cartela)

        return jsonify({"sucesso": True, "cartelas": cartelas})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


# ========== API DE VERSÃO ==========
@app.route("/api/version", methods=["GET"])
def api_version():
    return jsonify({"app_version": get_version()})


# ============================================================
#  SISTEMA DE RIFA - ROTAS (SQLite + Autenticação)
# ============================================================


@app.route("/rifa/auth/status", methods=["GET"])
def rifa_auth_status():
    """Retorna o status de autenticação (público, para o frontend)"""
    return jsonify({"sucesso": True, "autenticado": session.get("admin_autenticado", False)})


@app.route("/rifa/estado", methods=["GET"])
def rifa_estado():
    """Retorna o estado atual (público - para visão de sorteio)"""
    rifa_ativa = db_models.obter_rifa_ativa()
    historico = db_models.obter_historico()
    return jsonify({"sucesso": True, "rifa_ativa": rifa_ativa, "historico": historico})


@app.route("/rifa/criar", methods=["POST"])
@login_required
def rifa_criar():
    """Cria uma nova rifa. Se já existir uma ativa, encerra e move para histórico."""
    try:
        dados_req = request.json
        nome = dados_req.get("nome", "").strip()
        descricao = dados_req.get("descricao", "").strip()
        custo_item = float(dados_req.get("custo_item", 0))
        preco_unitario = float(dados_req.get("preco_unitario", 0))
        minimo = int(dados_req.get("minimo", 1))
        maximo = int(dados_req.get("maximo", 100))
        data_fim_vendas = dados_req.get("data_fim_vendas", "")
        data_sorteio = dados_req.get("data_sorteio", "")

        # Validações
        if not nome:
            return jsonify({"erro": "Nome da rifa é obrigatório"}), 400
        if minimo >= maximo:
            return jsonify({"erro": "Valor mínimo deve ser menor que o máximo"}), 400
        if preco_unitario <= 0:
            return jsonify({"erro": "Preço unitário deve ser maior que zero"}), 400
        if custo_item < 0:
            return jsonify({"erro": "Custo do item não pode ser negativo"}), 400

        # Encerra rifa ativa existente
        rifa_ativa = db_models.obter_rifa_ativa()
        if rifa_ativa:
            db_models.encerrar_rifa(rifa_ativa["id"])

        # Cria nova rifa com ID único (timestamp + sufixo aleatório)
        nova_rifa_id = f"rifa_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        db_models.criar_rifa(
            {
                "id": nova_rifa_id,
                "nome": nome,
                "descricao": descricao,
                "custo_item": custo_item,
                "preco_unitario": preco_unitario,
                "minimo": minimo,
                "maximo": maximo,
                "data_criacao": datetime.now().strftime("%d/%m/%Y"),
                "data_fim_vendas": data_fim_vendas,
                "data_sorteio": data_sorteio,
            }
        )
        db_models.definir_rifa_ativa(nova_rifa_id)

        nova_rifa = db_models.obter_rifa_por_id(nova_rifa_id)

        return jsonify({"sucesso": True, "mensagem": "Rifa criada com sucesso", "rifa": nova_rifa})
    except ValueError as e:
        return jsonify({"erro": f"Dados inválidos: {str(e)}"}), 400
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/editar", methods=["POST"])
@login_required
def rifa_editar():
    """Edita os metadados da rifa ativa"""
    try:
        req = request.json or {}
        rifa = db_models.obter_rifa_ativa()
        if not rifa:
            return jsonify({"erro": "Não há rifa ativa"}), 400

        nome = str(req.get("nome", rifa.get("nome", ""))).strip()
        descricao = str(req.get("descricao", rifa.get("descricao", ""))).strip()
        custo_item = float(req.get("custo_item", rifa.get("custo_item", 0)))
        preco_unitario = float(req.get("preco_unitario", rifa.get("preco_unitario", 0)))
        minimo = int(req.get("minimo", rifa.get("minimo", 1)))
        maximo = int(req.get("maximo", rifa.get("maximo", 100)))
        data_fim_vendas = req.get("data_fim_vendas", rifa.get("data_fim_vendas", ""))
        data_sorteio = req.get("data_sorteio", rifa.get("data_sorteio", ""))

        # Validações
        if not nome:
            return jsonify({"erro": "Nome da rifa é obrigatório"}), 400
        if minimo >= maximo:
            return jsonify({"erro": "Valor mínimo deve ser menor que o máximo"}), 400
        if preco_unitario <= 0:
            return jsonify({"erro": "Preço unitário deve ser maior que zero"}), 400
        if custo_item < 0:
            return jsonify({"erro": "Custo do item não pode ser negativo"}), 400

        # Impede intervalo que exclua números já vendidos
        numeros_vendidos = list(rifa.get("numeros", {}).keys())
        if numeros_vendidos:
            nums_int = [int(n) for n in numeros_vendidos]
            if min(nums_int) < minimo or max(nums_int) > maximo:
                return jsonify({"erro": "O novo intervalo exclui números já vendidos"}), 400

        db_models.atualizar_rifa(
            rifa["id"],
            {
                "nome": nome,
                "descricao": descricao,
                "custo_item": custo_item,
                "preco_unitario": preco_unitario,
                "minimo": minimo,
                "maximo": maximo,
                "data_fim_vendas": data_fim_vendas,
                "data_sorteio": data_sorteio,
            },
        )

        rifa_atualizada = db_models.obter_rifa_por_id(rifa["id"])
        return jsonify({"sucesso": True, "rifa": rifa_atualizada})
    except ValueError as e:
        return jsonify({"erro": f"Dados inválidos: {str(e)}"}), 400
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/excluir", methods=["DELETE"])
@login_required
def rifa_excluir():
    """Exclui permanentemente a rifa ativa"""
    try:
        rifa = db_models.obter_rifa_ativa()
        if not rifa:
            return jsonify({"erro": "Não há rifa ativa"}), 400

        rifa_id = rifa["id"]
        db_models.excluir_rifa(rifa_id)

        return jsonify({"sucesso": True, "rifa": rifa})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/restaurar", methods=["POST"])
@login_required
def rifa_restaurar():
    """Restaura uma rifa excluída/encerrada como ativa"""
    try:
        obj = request.json
        if not obj or not obj.get("id") or not obj.get("nome"):
            return jsonify({"erro": "Objeto de rifa inválido"}), 400

        # Se há rifa ativa, encerra
        rifa_ativa = db_models.obter_rifa_ativa()
        if rifa_ativa:
            db_models.encerrar_rifa(rifa_ativa["id"])

        # Reinsere a rifa
        db_models.criar_rifa(
            {
                "id": obj["id"],
                "nome": obj["nome"],
                "descricao": obj.get("descricao", ""),
                "custo_item": obj.get("custo_item", 0),
                "preco_unitario": obj.get("preco_unitario", 0),
                "minimo": obj.get("minimo", 1),
                "maximo": obj.get("maximo", 100),
                "data_criacao": obj.get("data_criacao", datetime.now().strftime("%d/%m/%Y")),
                "data_fim_vendas": obj.get("data_fim_vendas", ""),
                "data_sorteio": obj.get("data_sorteio", ""),
            }
        )
        db_models.definir_rifa_ativa(obj["id"])

        rifa_restaurada = db_models.obter_rifa_por_id(obj["id"])
        return jsonify({"sucesso": True, "rifa": rifa_restaurada})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/restaurar-historico", methods=["POST"])
@login_required
def rifa_restaurar_historico():
    """Reinsere uma rifa no histórico"""
    try:
        obj = request.json
        if not obj or not obj.get("id"):
            return jsonify({"erro": "Objeto de rifa inválido"}), 400

        # Reinsere como encerrada
        db_models.criar_rifa(
            {
                "id": obj["id"],
                "nome": obj["nome"],
                "descricao": obj.get("descricao", ""),
                "custo_item": obj.get("custo_item", 0),
                "preco_unitario": obj.get("preco_unitario", 0),
                "minimo": obj.get("minimo", 1),
                "maximo": obj.get("maximo", 100),
                "data_criacao": obj.get("data_criacao", ""),
                "data_fim_vendas": obj.get("data_fim_vendas", ""),
                "data_sorteio": obj.get("data_sorteio", ""),
            }
        )
        db_models.encerrar_rifa(obj["id"])

        return jsonify({"sucesso": True})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/cadastrar-comprador", methods=["POST"])
@login_required
def rifa_cadastrar_comprador():
    """Cadastra um novo comprador na rifa ativa"""
    try:
        dados_req = request.json
        nome = dados_req.get("nome", "").strip()
        telefone = dados_req.get("telefone", "").strip()
        email = dados_req.get("email", "").strip()

        if not nome:
            return jsonify({"erro": "Nome é obrigatório"}), 400
        if not telefone:
            return jsonify({"erro": "Telefone é obrigatório"}), 400

        rifa = db_models.obter_rifa_ativa()
        if not rifa:
            return jsonify({"erro": "Não há rifa ativa"}), 400

        # Gera ID único para o comprador
        comprador_id = f"c_{uuid.uuid4().hex[:8]}"
        db_models.cadastrar_comprador(
            {
                "id": comprador_id,
                "nome": nome,
                "telefone": telefone,
                "email": email,
                "rifa_id": rifa["id"],
            }
        )

        return jsonify({"sucesso": True, "comprador_id": comprador_id, "nome": nome})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/compradores", methods=["GET"])
@login_required
def rifa_listar_compradores():
    """Lista todos os compradores da rifa ativa"""
    rifa = db_models.obter_rifa_ativa()
    if not rifa:
        return jsonify({"sucesso": True, "compradores": {}})

    return jsonify({"sucesso": True, "compradores": rifa.get("compradores", {})})


@app.route("/rifa/vender", methods=["POST"])
@login_required
def rifa_vender():
    """Marca um número como vendido"""
    try:
        dados_req = request.json
        numero = int(dados_req.get("numero"))
        comprador_id = dados_req.get("comprador_id", "").strip()

        rifa = db_models.obter_rifa_ativa()
        if not rifa:
            return jsonify({"erro": "Não há rifa ativa"}), 400

        # Validações
        if numero < rifa["minimo"] or numero > rifa["maximo"]:
            return (
                jsonify({"erro": f'Número fora do intervalo ({rifa["minimo"]}-{rifa["maximo"]})'}),
                400,
            )

        if db_models.numero_ja_vendido(rifa["id"], numero):
            return jsonify({"erro": "Este número já foi vendido"}), 400

        if comprador_id:
            comprador = db_models.obter_comprador(comprador_id)
            if not comprador:
                return jsonify({"erro": "Comprador não encontrado"}), 400

        # Registra venda
        db_models.vender_numero(
            {
                "numero": numero,
                "rifa_id": rifa["id"],
                "comprador_id": comprador_id if comprador_id else None,
            }
        )

        return jsonify({"sucesso": True, "numero": numero, "comprador_id": comprador_id})
    except ValueError:
        return jsonify({"erro": "Número inválido"}), 400
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/liberar", methods=["POST"])
@login_required
def rifa_liberar():
    """Libera um número vendido"""
    try:
        dados_req = request.json
        numero = int(dados_req.get("numero"))

        rifa = db_models.obter_rifa_ativa()
        if not rifa:
            return jsonify({"erro": "Não há rifa ativa"}), 400

        if not db_models.numero_ja_vendido(rifa["id"], numero):
            return jsonify({"erro": "Este número não está vendido"}), 400

        db_models.liberar_numero(rifa["id"], numero)

        return jsonify({"sucesso": True, "numero": numero})
    except ValueError:
        return jsonify({"erro": "Número inválido"}), 400
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/sortear", methods=["POST"])
@login_required
def rifa_sortear():
    """Sorteia um vencedor entre os números vendidos"""
    try:
        rifa = db_models.obter_rifa_ativa()
        if not rifa:
            return jsonify({"erro": "Não há rifa ativa"}), 400

        numeros_vendidos = list(rifa.get("numeros", {}).keys())
        if not numeros_vendidos:
            return jsonify({"erro": "Nenhum número vendido para sortear"}), 400

        # Sorteia
        numero_vencedor = int(random.choice(numeros_vendidos))
        venda_info = rifa["numeros"][str(numero_vencedor)]
        comprador_id = venda_info.get("comprador_id")

        # Busca dados do comprador
        nome_exibido = "Anônimo"
        telefone_exibido = "****"

        if comprador_id:
            comprador = db_models.obter_comprador(comprador_id)
            if comprador:
                nome_exibido = _anonimizar_nome(comprador["nome"])
                telefone_exibido = _anonimizar_telefone(comprador["telefone"])

        # Registra vencedor
        sorteado_em = datetime.now().isoformat()
        db_models.registrar_vencedor(
            {
                "rifa_id": rifa["id"],
                "numero": numero_vencedor,
                "comprador_id": comprador_id,
                "sorteado_em": sorteado_em,
                "nome_exibido": nome_exibido,
                "telefone_exibido": telefone_exibido,
            }
        )

        return jsonify(
            {
                "sucesso": True,
                "vencedor": {
                    "numero": numero_vencedor,
                    "nome_exibido": nome_exibido,
                    "telefone_exibido": telefone_exibido,
                    "sorteado_em": sorteado_em,
                },
            }
        )
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/encerrar", methods=["POST"])
@login_required
def rifa_encerrar():
    """Encerra a rifa ativa"""
    try:
        rifa = db_models.obter_rifa_ativa()
        if not rifa:
            return jsonify({"erro": "Não há rifa ativa"}), 400

        # encerrar_rifa retorna os totais calculados no momento do encerramento
        totais = db_models.encerrar_rifa(rifa["id"])

        return jsonify(
            {
                "sucesso": True,
                "mensagem": "Rifa encerrada com sucesso",
                "total_vendidos": totais["total_vendidos"],
                "total_arrecadado": totais["total_arrecadado"],
            }
        )
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


@app.route("/rifa/excluir-historico/<rifa_id>", methods=["DELETE"])
@login_required
def rifa_excluir_historico(rifa_id):
    """Exclui uma rifa do histórico"""
    try:
        rifa = db_models.obter_rifa_por_id(rifa_id)
        if not rifa or rifa["status"] != "encerrada":
            return jsonify({"erro": "Rifa não encontrada no histórico"}), 404

        db_models.excluir_rifa(rifa_id)

        return jsonify({"sucesso": True})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500


# ========== INICIALIZAÇÃO ==========
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n🎲 Sistema de Sorteios v{get_version()}")
    print(f"📁 Banco de dados: {db_models.DB_PATH}")
    print("🔐 Senha admin padrão: admin123 (altere via RIFA_ADMIN_SENHA ou na interface)")
    app.run(host="0.0.0.0", port=port, debug=False)
