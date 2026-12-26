"""
Fixtures compartilhadas para os testes
"""

import os
import sys
import json
import tempfile
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402
from app import app  # noqa: E402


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
def rifa_temp_dir(monkeypatch):
    """
    Redireciona DATA_RIFAS_PATH para um arquivo temporário
    durante os testes, evitando poluir o JSON real.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = os.path.join(tmp_dir, "rifas.json")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump({"rifa_ativa": None, "historico": []}, f)

        monkeypatch.setattr(app_module, "DATA_RIFAS_PATH", tmp_path)
        yield tmp_path
