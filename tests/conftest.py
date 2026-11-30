"""
Configuração compartilhada dos testes (fixtures do pytest).

Nenhum teste aqui chama o Gemini: a IA é o stub ou um "espião" falso,
então rodar os testes não gasta token nem precisa de chave de API.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import pre_processamento


@pytest.fixture(autouse=True)
def limpar_historico():
    """
    ISOLAMENTO DE ESTADO: o controle de duplicadas e de limite por minuto
    fica em memória (global). Sem zerar, o que um teste envia afetaria
    o próximo. Roda automaticamente antes e depois de cada teste.
    """
    pre_processamento._historico.clear()
    yield
    pre_processamento._historico.clear()


@pytest.fixture
def client():
    """Cliente HTTP falso: chama a API em memória, sem subir o uvicorn."""
    return TestClient(app)
