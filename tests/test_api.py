"""
Testes da API (app/main.py e app/routers/mensagens.py).

Tipos de teste usados neste arquivo:
  [INTEGRAÇÃO]     sobe a API em memória e faz requisições HTTP de verdade
                   (rota + validação + pré-processamento + serviço juntos)
  [ESPIÃO / MOCK]  troca a IA por uma função falsa que registra cada chamada,
                   para provar QUANDO e COM QUE TEXTO a IA é chamada
  [PARAMETRIZADO]  o mesmo teste com vários valores de entrada
  [NEGATIVO]       entradas inválidas devem dar o erro certo (422, 405, 404)
  [CONTRATO]       formato do JSON de resposta
  [ESTADO]         duplicadas e limite por minuto, vistos pela API

Nenhum destes testes chama o Gemini: não gastam token.
"""
import pytest

from app.routers import mensagens
from app.schemas import AnaliseIA, Departamento, Sentimento, Urgencia

TEL = "5519999999999"


# ---------------------------------------------------------------------------
# Espião da IA: substitui analisar_mensagem por uma versão falsa que anota
# cada texto recebido em uma lista.
# ---------------------------------------------------------------------------
@pytest.fixture
def espia_ia(monkeypatch):
    chamadas: list[str] = []

    def ia_falsa(texto: str) -> AnaliseIA:
        chamadas.append(texto)
        return AnaliseIA(
            departamento=Departamento.FINANCEIRO,
            categoria="cobranca_indevida",
            urgencia=Urgencia.ALTA,
            sentimento=Sentimento.IRRITADO,
            resumo="Cobrança duplicada.",
            resposta_sugerida="Vamos verificar a cobrança.",
            confianca=0.9,
        )

    monkeypatch.setattr(mensagens, "analisar_mensagem", ia_falsa)
    return chamadas


def enviar(client, texto, telefone=TEL):
    return client.post("/mensagens", json={"telefone": telefone, "texto": texto})


# ===========================================================================
# [INTEGRAÇÃO] rotas básicas
# ===========================================================================
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_raiz_orienta_o_usuario_em_vez_de_404(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["documentacao"] == "/docs"


# ===========================================================================
# [INTEGRAÇÃO + CONTRATO] mensagem válida percorre o fluxo completo
# ===========================================================================
def test_mensagem_valida_e_analisada(client, espia_ia):
    r = enviar(client, "Fui cobrado duas vezes no cartão!")
    corpo = r.json()

    assert r.status_code == 200
    assert corpo["status"] == "analisado"
    assert corpo["telefone"] == TEL
    assert corpo["analise"]["departamento"] == "financeiro"
    assert corpo["resposta_automatica"] is None
    assert len(espia_ia) == 1                      # a IA foi chamada 1 vez


def test_resposta_traz_todos_os_campos_do_contrato(client):
    # Usa o stub real (sem espião) para validar o formato do JSON de saída.
    corpo = enviar(client, "Fui cobrado duas vezes no cartão!").json()
    assert set(corpo) == {
        "telefone", "mensagem_original", "status",
        "motivo", "resposta_automatica", "analise",
    }
    assert set(corpo["analise"]) == {
        "departamento", "categoria", "urgencia", "sentimento",
        "resumo", "resposta_sugerida", "confianca",
    }


def test_telefone_com_mascara_e_normalizado_na_resposta(client, espia_ia):
    corpo = enviar(client, "Fui cobrado duas vezes", telefone="(19) 99999-9999").json()
    assert corpo["telefone"] == "5519999999999"


# ===========================================================================
# [ESPIÃO / MOCK] a IA recebe o texto JÁ LIMPO (economia de tokens)
# ===========================================================================
def test_ia_recebe_texto_limpo_e_nao_o_original(client, espia_ia):
    enviar(client, "socorrooooo   https://site.com   fui cobrado")
    assert espia_ia == ["socorrooo fui cobrado"]


# ===========================================================================
# [ESPIÃO / MOCK + PARAMETRIZADO] a IA NÃO é chamada quando não precisa
# Este é o teste principal da regra "não gastar token com besteira".
# ===========================================================================
@pytest.mark.parametrize(
    "texto",
    [
        "Oi",              # saudação      -> resposta automática
        "Valeu!!",         # agradecimento -> resposta automática
        "ok",              # confirmação   -> resposta automática
        "👍",              # só emoji      -> descartada
        "kkkkkkkk",        # risada        -> descartada
        "   ",             # só espaços    -> descartada
        "12345",           # só números    -> descartada
    ],
)
def test_ia_nao_e_chamada_para_mensagens_sem_valor(client, espia_ia, texto):
    r = enviar(client, texto)
    assert r.status_code == 200
    assert r.json()["analise"] is None
    assert espia_ia == []                          # zero chamadas à IA


def test_ia_nao_e_chamada_com_telefone_invalido(client, espia_ia):
    r = enviar(client, "Fui cobrado duas vezes", telefone="123")
    assert r.json()["motivo"] == "telefone_invalido"
    assert espia_ia == []


# ===========================================================================
# [INTEGRAÇÃO] respostas automáticas e descartes
# ===========================================================================
def test_saudacao_devolve_resposta_automatica(client, espia_ia):
    corpo = enviar(client, "Bom dia").json()
    assert corpo["status"] == "resposta_automatica"
    assert corpo["motivo"] == "saudacao"
    assert corpo["resposta_automatica"]


def test_descarte_retorna_200_e_nao_erro(client, espia_ia):
    # Importante para o webhook do WhatsApp: erro (4xx/5xx) faz a Meta
    # reenviar a mensagem. Descarte tem que ser 200 com status "descartado".
    r = enviar(client, "👍")
    assert r.status_code == 200
    assert r.json()["status"] == "descartado"
    assert r.json()["motivo"] == "sem_conteudo"


# ===========================================================================
# [ESTADO] duplicadas e limite por minuto, vistos pela API
# ===========================================================================
def test_mensagem_duplicada_chama_a_ia_so_uma_vez(client, espia_ia):
    enviar(client, "Fui cobrado duas vezes")
    r = enviar(client, "Fui cobrado duas vezes")
    assert r.json()["motivo"] == "mensagem_duplicada"
    assert len(espia_ia) == 1


def test_sexta_mensagem_no_minuto_e_bloqueada(client, espia_ia):
    for i in range(5):
        assert enviar(client, f"problema numero {i}").json()["status"] == "analisado"

    r = enviar(client, "problema numero 99")
    assert r.json()["status"] == "descartado"
    assert r.json()["motivo"] == "limite_de_mensagens"
    assert len(espia_ia) == 5                      # a 6ª não chegou à IA


# ===========================================================================
# [NEGATIVO] requisições inválidas
# ===========================================================================
def test_422_quando_falta_o_texto(client):
    r = client.post("/mensagens", json={"telefone": TEL})
    assert r.status_code == 422


def test_422_quando_falta_o_telefone(client):
    r = client.post("/mensagens", json={"texto": "Fui cobrado duas vezes"})
    assert r.status_code == 422


def test_422_quando_texto_e_string_vazia(client):
    r = client.post("/mensagens", json={"telefone": TEL, "texto": ""})
    assert r.status_code == 422


def test_422_quando_corpo_nao_e_json_valido(client):
    r = client.post("/mensagens", content="isso não é json",
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_405_get_em_rota_que_so_aceita_post(client):
    # É o erro "Method Not Allowed" de abrir /mensagens no navegador.
    assert client.get("/mensagens").status_code == 405


def test_404_rota_inexistente(client):
    assert client.get("/rota-que-nao-existe").status_code == 404
