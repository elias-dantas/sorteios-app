"""
Testes do sistema de Rifa - rotas, validações e lógica de negócio
"""


def _admin(client):
    """Autentica o cliente como admin (shortcut para testes)"""
    with client.session_transaction() as sess:
        sess["admin_autenticado"] = True
    return client


# ============================================================
#  ESTADO E CRIAÇÃO
# ============================================================


class TestRifaEstado:
    """Testes do endpoint /rifa/estado"""

    def test_estado_inicial(self, client):
        """Estado inicial sem rifa ativa"""
        resp = client.get("/rifa/estado")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["sucesso"] is True
        assert data["rifa_ativa"] is None
        assert data["historico"] == []


class TestRifaCriar:
    """Testes de criação de rifa"""

    def _payload(self, **overrides):
        base = {
            "nome": "Rifa Teste",
            "descricao": "Prêmio teste",
            "custo_item": 100,
            "preco_unitario": 5,
            "minimo": 1,
            "maximo": 50,
            "data_fim_vendas": "2026-12-31",
            "data_sorteio": "2027-01-05",
        }
        base.update(overrides)
        return base

    def test_criar_rifa_sucesso(self, client):
        _admin(client)
        resp = client.post("/rifa/criar", json=self._payload())
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["sucesso"] is True
        assert data["rifa"]["nome"] == "Rifa Teste"
        assert data["rifa"]["status"] == "ativa"

    def test_criar_rifa_sem_nome(self, client):
        _admin(client)
        resp = client.post("/rifa/criar", json=self._payload(nome=""))
        assert resp.status_code == 400

    def test_criar_rifa_minimo_maior_que_maximo(self, client):
        _admin(client)
        resp = client.post("/rifa/criar", json=self._payload(minimo=100, maximo=10))
        assert resp.status_code == 400

    def test_criar_rifa_preco_zero(self, client):
        _admin(client)
        resp = client.post("/rifa/criar", json=self._payload(preco_unitario=0))
        assert resp.status_code == 400

    def test_criar_rifa_custo_negativo(self, client):
        _admin(client)
        resp = client.post("/rifa/criar", json=self._payload(custo_item=-10))
        assert resp.status_code == 400

    def test_criar_segunda_rifa_encerra_primeira(self, client):
        _admin(client)
        client.post("/rifa/criar", json=self._payload(nome="Rifa 1"))
        resp = client.post("/rifa/criar", json=self._payload(nome="Rifa 2"))
        assert resp.status_code == 200

        estado = client.get("/rifa/estado").get_json()
        assert estado["rifa_ativa"]["nome"] == "Rifa 2"
        assert len(estado["historico"]) == 1
        assert estado["historico"][0]["nome"] == "Rifa 1"
        assert estado["historico"][0]["status"] == "encerrada"


# ============================================================
#  EDITAR
# ============================================================


class TestRifaEditar:
    """Testes de edição de rifa"""

    def _criar(self, client):
        _admin(client)
        return client.post(
            "/rifa/criar",
            json={
                "nome": "Rifa Editável",
                "descricao": "Desc",
                "custo_item": 50,
                "preco_unitario": 10,
                "minimo": 1,
                "maximo": 100,
                "data_fim_vendas": "2026-12-31",
                "data_sorteio": "2027-01-05",
            },
        )

    def test_editar_nome(self, client):
        self._criar(client)
        _admin(client)
        resp = client.post("/rifa/editar", json={"nome": "Rifa Renomeada"})
        assert resp.status_code == 200
        assert client.get("/rifa/estado").get_json()["rifa_ativa"]["nome"] == "Rifa Renomeada"

    def test_editar_data_sorteio(self, client):
        self._criar(client)
        _admin(client)
        resp = client.post("/rifa/editar", json={"data_sorteio": "2027-02-01"})
        assert resp.status_code == 200
        assert client.get("/rifa/estado").get_json()["rifa_ativa"]["data_sorteio"] == "2027-02-01"

    def test_editar_sem_rifa_ativa(self, client):
        _admin(client)
        resp = client.post("/rifa/editar", json={"nome": "X"})
        assert resp.status_code == 400

    def test_editar_intervalo_que_exclui_vendidos(self, client):
        self._criar(client)
        _admin(client)
        cid = client.post(
            "/rifa/cadastrar-comprador", json={"nome": "João", "telefone": "11999999999"}
        ).get_json()["comprador_id"]
        client.post("/rifa/vender", json={"numero": 50, "comprador_id": cid})

        _admin(client)
        resp = client.post("/rifa/editar", json={"maximo": 40})
        assert resp.status_code == 400


# ============================================================
#  COMPRADORES
# ============================================================


class TestRifaCompradores:
    """Testes de cadastro de compradores"""

    def _criar_rifa(self, client):
        _admin(client)
        client.post(
            "/rifa/criar",
            json={
                "nome": "Rifa",
                "descricao": "D",
                "custo_item": 10,
                "preco_unitario": 5,
                "minimo": 1,
                "maximo": 100,
                "data_fim_vendas": "2026-12-31",
                "data_sorteio": "2027-01-05",
            },
        )

    def test_cadastrar_comprador(self, client):
        self._criar_rifa(client)
        _admin(client)
        resp = client.post(
            "/rifa/cadastrar-comprador",
            json={"nome": "Maria Silva", "telefone": "11988887777", "email": "m@x.com"},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["nome"] == "Maria Silva"
        assert data["comprador_id"].startswith("c_")

    def test_cadastrar_sem_nome(self, client):
        self._criar_rifa(client)
        _admin(client)
        resp = client.post(
            "/rifa/cadastrar-comprador", json={"nome": "", "telefone": "11988887777"}
        )
        assert resp.status_code == 400

    def test_cadastrar_sem_telefone(self, client):
        self._criar_rifa(client)
        _admin(client)
        resp = client.post("/rifa/cadastrar-comprador", json={"nome": "João", "telefone": ""})
        assert resp.status_code == 400

    def test_listar_compradores(self, client):
        self._criar_rifa(client)
        _admin(client)
        client.post("/rifa/cadastrar-comprador", json={"nome": "A", "telefone": "11111111111"})
        _admin(client)
        client.post("/rifa/cadastrar-comprador", json={"nome": "B", "telefone": "22222222222"})
        resp = client.get("/rifa/compradores").get_json()
        assert len(resp["compradores"]) == 2


# ============================================================
#  VENDER / LIBERAR
# ============================================================


class TestRifaVender:
    """Testes de venda e liberação de números"""

    def _setup(self, client):
        _admin(client)
        client.post(
            "/rifa/criar",
            json={
                "nome": "R",
                "descricao": "D",
                "custo_item": 10,
                "preco_unitario": 5,
                "minimo": 1,
                "maximo": 100,
                "data_fim_vendas": "2026-12-31",
                "data_sorteio": "2027-01-05",
            },
        )
        _admin(client)
        cid = client.post(
            "/rifa/cadastrar-comprador", json={"nome": "X", "telefone": "11111111111"}
        ).get_json()["comprador_id"]
        return cid

    def test_vender_numero(self, client):
        cid = self._setup(client)
        _admin(client)
        resp = client.post("/rifa/vender", json={"numero": 42, "comprador_id": cid})
        assert resp.status_code == 200
        assert resp.get_json()["numero"] == 42

    def test_vender_fora_do_intervalo(self, client):
        cid = self._setup(client)
        _admin(client)
        resp = client.post("/rifa/vender", json={"numero": 999, "comprador_id": cid})
        assert resp.status_code == 400

    def test_vender_numero_duplicado(self, client):
        cid = self._setup(client)
        _admin(client)
        client.post("/rifa/vender", json={"numero": 7, "comprador_id": cid})
        _admin(client)
        resp = client.post("/rifa/vender", json={"numero": 7, "comprador_id": cid})
        assert resp.status_code == 400

    def test_liberar_numero(self, client):
        cid = self._setup(client)
        _admin(client)
        client.post("/rifa/vender", json={"numero": 10, "comprador_id": cid})
        _admin(client)
        resp = client.post("/rifa/liberar", json={"numero": 10})
        assert resp.status_code == 200

        _admin(client)
        resp2 = client.post("/rifa/vender", json={"numero": 10, "comprador_id": cid})
        assert resp2.status_code == 200

    def test_liberar_numero_nao_vendido(self, client):
        self._setup(client)
        _admin(client)
        resp = client.post("/rifa/liberar", json={"numero": 99})
        assert resp.status_code == 400


# ============================================================
#  SORTEIO
# ============================================================


class TestRifaSortear:
    """Testes do sorteio de vencedor"""

    def _setup_com_vendas(self, client):
        _admin(client)
        client.post(
            "/rifa/criar",
            json={
                "nome": "R",
                "descricao": "D",
                "custo_item": 10,
                "preco_unitario": 5,
                "minimo": 1,
                "maximo": 100,
                "data_fim_vendas": "2026-12-31",
                "data_sorteio": "2027-01-05",
            },
        )
        _admin(client)
        cid = client.post(
            "/rifa/cadastrar-comprador",
            json={"nome": "João Carlos Silva", "telefone": "11999999999"},
        ).get_json()["comprador_id"]
        for n in [5, 12, 27, 42, 88]:
            _admin(client)
            client.post("/rifa/vender", json={"numero": n, "comprador_id": cid})

    def test_sortear_vencedor(self, client):
        self._setup_com_vendas(client)
        _admin(client)
        resp = client.post("/rifa/sortear")
        assert resp.status_code == 200
        v = resp.get_json()["vencedor"]
        assert v["numero"] in [5, 12, 27, 42, 88]
        assert "S****" in v["nome_exibido"] or "J" in v["nome_exibido"]
        assert "xxxx" in v["telefone_exibido"]

    def test_sortear_sem_vendas(self, client):
        _admin(client)
        client.post(
            "/rifa/criar",
            json={
                "nome": "R",
                "descricao": "D",
                "custo_item": 10,
                "preco_unitario": 5,
                "minimo": 1,
                "maximo": 100,
                "data_fim_vendas": "2026-12-31",
                "data_sorteio": "2027-01-05",
            },
        )
        _admin(client)
        resp = client.post("/rifa/sortear")
        assert resp.status_code == 400

    def test_anonimizacao_nome_completo(self, client):
        """'João Carlos Silva' deve virar algo como 'João C. S****a'"""
        self._setup_com_vendas(client)
        _admin(client)
        v = client.post("/rifa/sortear").get_json()["vencedor"]
        nome = v["nome_exibido"]
        assert "João" in nome
        assert "****" in nome

    def test_anonimizacao_telefone(self, client):
        self._setup_com_vendas(client)
        _admin(client)
        v = client.post("/rifa/sortear").get_json()["vencedor"]
        tel = v["telefone_exibido"]
        assert "xxxx" in tel
        assert "(11)" in tel


# ============================================================
#  ENCERRAR / EXCLUIR / HISTÓRICO
# ============================================================


class TestRifaEncerrar:
    """Testes de encerramento e histórico"""

    def _criar_com_venda(self, client):
        _admin(client)
        client.post(
            "/rifa/criar",
            json={
                "nome": "R",
                "descricao": "D",
                "custo_item": 100,
                "preco_unitario": 10,
                "minimo": 1,
                "maximo": 50,
                "data_fim_vendas": "2026-12-31",
                "data_sorteio": "2027-01-05",
            },
        )
        _admin(client)
        cid = client.post(
            "/rifa/cadastrar-comprador", json={"nome": "A", "telefone": "11111111111"}
        ).get_json()["comprador_id"]
        for n in [1, 2, 3]:
            _admin(client)
            client.post("/rifa/vender", json={"numero": n, "comprador_id": cid})

    def test_encerrar_move_para_historico(self, client):
        self._criar_com_venda(client)
        _admin(client)
        resp = client.post("/rifa/encerrar")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["total_vendidos"] == 3
        assert data["total_arrecadado"] == 30

        estado = client.get("/rifa/estado").get_json()
        assert estado["rifa_ativa"] is None
        assert len(estado["historico"]) == 1

    def test_excluir_rifa_ativa(self, client):
        self._criar_com_venda(client)
        _admin(client)
        resp = client.delete("/rifa/excluir")
        assert resp.status_code == 200
        assert client.get("/rifa/estado").get_json()["rifa_ativa"] is None

    def test_restaurar_rifa_excluida(self, client):
        self._criar_com_venda(client)
        _admin(client)
        excluida = client.delete("/rifa/excluir").get_json()["rifa"]
        _admin(client)
        resp = client.post("/rifa/restaurar", json=excluida)
        assert resp.status_code == 200
        assert client.get("/rifa/estado").get_json()["rifa_ativa"] is not None

    def test_excluir_do_historico(self, client):
        self._criar_com_venda(client)
        _admin(client)
        client.post("/rifa/encerrar")
        hid = client.get("/rifa/estado").get_json()["historico"][0]["id"]
        _admin(client)
        resp = client.delete("/rifa/excluir-historico/" + hid)
        assert resp.status_code == 200
        assert len(client.get("/rifa/estado").get_json()["historico"]) == 0


# ============================================================
#  AUTENTICAÇÃO
# ============================================================


class TestAutenticacao:
    """Testes de autenticação das rotas de rifa"""

    def test_criar_rifa_sem_autenticacao(self, client):
        """Rotas POST de rifa devem retornar 401 sem autenticação"""
        resp = client.post(
            "/rifa/criar",
            json={
                "nome": "X",
                "descricao": "D",
                "custo_item": 10,
                "preco_unitario": 5,
                "minimo": 1,
                "maximo": 100,
                "data_fim_vendas": "2026-12-31",
                "data_sorteio": "2027-01-05",
            },
        )
        assert resp.status_code == 401

    def test_estado_rifa_publico(self, client):
        """GET /rifa/estado deve ser público"""
        resp = client.get("/rifa/estado")
        assert resp.status_code == 200

    def test_login_sucesso(self, client):
        resp = client.post("/admin/login", data={"senha": "admin123"})
        assert resp.status_code == 302

    def test_login_senha_errada(self, client):
        resp = client.post("/admin/login", data={"senha": "errada"})
        assert resp.status_code == 200


# ============================================================
#  ALTERAR SENHA
# ============================================================


class TestAlterarSenha:
    """Testes do endpoint de alteração de senha"""

    def test_alterar_senha_sem_auth(self, client):
        """Endpoint deve retornar 401 sem autenticação"""
        resp = client.post(
            "/admin/alterar-senha",
            json={"senha_atual": "x", "senha_nova": "nova123", "confirmar_nova": "nova123"},
        )
        assert resp.status_code == 401

    def test_alterar_senha_sucesso(self, client):
        """Admin autenticado pode alterar a senha"""
        _admin(client)
        resp = client.post(
            "/admin/alterar-senha",
            json={
                "senha_atual": "admin123",
                "senha_nova": "nova123456",
                "confirmar_nova": "nova123456",
            },
        )
        assert resp.status_code == 200
        assert resp.get_json()["sucesso"] is True

    def test_alterar_senha_atual_errada(self, client):
        _admin(client)
        resp = client.post(
            "/admin/alterar-senha",
            json={"senha_atual": "errada", "senha_nova": "nova123", "confirmar_nova": "nova123"},
        )
        assert resp.status_code == 400

    def test_alterar_senha_nao_coincide(self, client):
        _admin(client)
        resp = client.post(
            "/admin/alterar-senha",
            json={
                "senha_atual": "admin123",
                "senha_nova": "nova123",
                "confirmar_nova": "diferente",
            },
        )
        assert resp.status_code == 400

    def test_alterar_senha_curta(self, client):
        _admin(client)
        resp = client.post(
            "/admin/alterar-senha",
            json={"senha_atual": "admin123", "senha_nova": "12", "confirmar_nova": "12"},
        )
        assert resp.status_code == 400

    def test_auth_status_publico(self, client):
        """Endpoint de status é público"""
        resp = client.get("/rifa/auth/status")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "autenticado" in data
