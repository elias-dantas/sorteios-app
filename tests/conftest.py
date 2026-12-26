"""
Fixtures compartilhadas para os testes
"""

import os
import sys
import tempfile
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app  # noqa: E402
import db  # noqa: E402
import db.models  # noqa: E402


@pytest.fixture
def client():
    """Cria um cliente de teste para a aplicação Flask"""
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def app_context():
    """Cria um contexto de aplicação para testes"""
    with app.app_context() as ctx:
        yield ctx


@pytest.fixture(autouse=True)
def db_temp(monkeypatch):
    """
    Cria um banco de dados temporário para cada teste,
    evitando poluir o banco real.
    """
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
    temp_db_path = temp_db.name
    temp_db.close()

    db.init_db(temp_db_path)
    monkeypatch.setattr(db, "DB_PATH", temp_db_path)

    yield temp_db_path

    try:
        os.unlink(temp_db_path)
    except OSError:
        pass


@pytest.fixture
def client_admin(client):
    """
    Cliente autenticado como admin (para testes de rotas protegidas).
    Simula login definindo a session diretamente.
    """
    with client.session_transaction() as sess:
        sess["admin_autenticado"] = True
    return client
