"""
Testes da camada de pré-processamento (app/services/pre_processamento.py).

Tipos de teste usados neste arquivo:
  [UNITÁRIO]       testa uma função isolada, sem API, sem IA, sem rede
  [PARAMETRIZADO]  o mesmo teste rodando com vários valores de entrada
  [LIMITE]         valores exatamente na borda de uma regra (ex.: 9 vs 10 dígitos)
  [REGRA DE NEGÓCIO] comportamento que o produto promete (ex.: "oi" não gasta IA)
  [ESTADO]         depende do histórico em memória (duplicadas, limite por minuto)
  [TEMPO / MOCK]   troca o relógio por um falso para simular a passagem do tempo
  [ORDEM DAS REGRAS] qual regra vence quando duas se aplicam
"""
from types import SimpleNamespace

import pytest

from app.services import pre_processamento as pre
from app.services.pre_processamento import Decisao, preparar

TEL = "5519999999999"


# ===========================================================================
# [UNITÁRIO + PARAMETRIZADO] normalizar_telefone
# Verifica se telefones em formatos diferentes viram o padrão 55 + DDD + número.
# ===========================================================================
@pytest.mark.parametrize(
    "entrada, esperado",
    [
        ("5519999999999", "5519999999999"),        # já no padrão
        ("(19) 99999-9999", "5519999999999"),      # com máscara, sem DDI
        ("+55 19 99999-9999", "5519999999999"),    # com + e espaços
        ("19999999999", "5519999999999"),          # celular sem DDI (11 dígitos)
        ("1933334444", "551933334444"),            # fixo sem DDI (10 dígitos)
    ],
)
def test_telefone_valido_e_normalizado(entrada, esperado):
    assert pre.normalizar_telefone(entrada) == esperado


@pytest.mark.parametrize(
    "entrada",
    [
        "",                  # vazio
        "123",               # curto demais
        "abc",               # sem dígitos
        "199999999",         # [LIMITE] 9 dígitos: um a menos que o mínimo (10)
        "551999999999999",   # [LIMITE] 15 dígitos: passa do máximo
        "441234567890",      # 12 dígitos, mas não é DDI do Brasil (55)
    ],
)
def test_telefone_invalido_retorna_none(entrada):
    assert pre.normalizar_telefone(entrada) is None


# ===========================================================================
# [UNITÁRIO] normalizar_texto
# Verifica a limpeza feita antes de mandar o texto para a IA.
# ===========================================================================
def test_texto_remove_espacos_extras():
    assert pre.normalizar_texto("  muito    espaço \n aqui  ") == "muito espaço aqui"


def test_texto_remove_links():
    # Links gastam token e não ajudam a classificar o problema.
    assert pre.normalizar_texto("veja https://site.com/x aqui") == "veja aqui"
    assert pre.normalizar_texto("veja www.site.com aqui") == "veja aqui"


def test_texto_reduz_letras_repetidas():
    # 4 ou mais letras iguais seguidas viram 3. Letras duplas normais ficam.
    assert pre.normalizar_texto("socorrooooo") == "socorrooo"
    assert pre.normalizar_texto("carro") == "carro"


def test_texto_remove_caracteres_de_controle():
    # Caracteres invisíveis (ex.: \x00) não devem chegar à IA.
    assert pre.normalizar_texto("oi\x00 tudo") == "oi tudo"


def test_texto_e_cortado_no_limite_maximo():
    # [LIMITE] texto enorme é cortado em MAX_CARACTERES para limitar tokens.
    enorme = " ".join(["palavra"] * 500)
    assert len(pre.normalizar_texto(enorme)) == pre.MAX_CARACTERES


# ===========================================================================
# [REGRA DE NEGÓCIO + PARAMETRIZADO] respostas automáticas (sem IA)
# Saudação, agradecimento e confirmação são respondidas direto: custo zero.
# ===========================================================================
@pytest.mark.parametrize(
    "texto, motivo",
    [
        ("Oi", "saudacao"),
        ("Olá!!", "saudacao"),               # acento e pontuação são ignorados
        ("BOM DIA", "saudacao"),             # maiúsculas são ignoradas
        ("boa   noite", "saudacao"),         # espaços extras são ignorados
        ("Valeu!!", "agradecimento"),
        ("Muito obrigada :)", "agradecimento"),
        ("ok", "confirmacao"),
        ("Beleza.", "confirmacao"),
    ],
)
def test_frases_simples_recebem_resposta_automatica(texto, motivo):
    r = preparar(TEL, texto)
    assert r.decisao == Decisao.RESPONDER
    assert r.motivo == motivo
    assert r.resposta  # tem texto de resposta


def test_saudacao_com_problema_vai_para_a_ia():
    # "Oi, fui cobrado duas vezes" NÃO é só saudação: tem problema real.
    r = preparar(TEL, "Oi, fui cobrado duas vezes")
    assert r.decisao == Decisao.PROCESSAR


# ===========================================================================
# [REGRA DE NEGÓCIO + PARAMETRIZADO] mensagens sem conteúdo são descartadas
# ===========================================================================
@pytest.mark.parametrize(
    "texto",
    [
        "👍",                       # só emoji
        "12345",                    # só números
        "!!! ???",                  # só símbolos
        "   ",                      # só espaços
        "kkkkkkkk",                 # risada (uma letra repetida)
        "https://site.com/promo",   # só link (vira texto vazio após a limpeza)
        "ab",                       # [LIMITE] 2 letras: abaixo do mínimo (3)
        "aaa",                      # [LIMITE] 3 letras, mas todas iguais
    ],
)
def test_sem_conteudo_e_descartado(texto):
    r = preparar(TEL, texto)
    assert r.decisao == Decisao.DESCARTAR
    assert r.motivo == "sem_conteudo"


def test_limite_minimo_de_letras_aceita_texto_curto_valido():
    # [LIMITE] "abc" tem 3 letras diferentes: está exatamente na borda e passa.
    assert preparar(TEL, "abc").decisao == Decisao.PROCESSAR


# ===========================================================================
# [REGRA DE NEGÓCIO] fluxo normal: mensagem real vai para a IA, já limpa
# ===========================================================================
def test_mensagem_valida_e_processada_com_texto_limpo():
    r = preparar("(19) 99999-9999", "Fui   cobrado duas vezes!  https://x.com")
    assert r.decisao == Decisao.PROCESSAR
    assert r.telefone == "5519999999999"           # telefone normalizado
    assert r.texto_limpo == "Fui cobrado duas vezes!"  # texto limpo, sem link


# ===========================================================================
# [ORDEM DAS REGRAS] telefone inválido vence qualquer outra regra
# ===========================================================================
def test_telefone_invalido_e_checado_antes_do_texto():
    # Mesmo com um texto perfeito, telefone inválido descarta.
    r = preparar("123", "Fui cobrado duas vezes no cartão")
    assert r.decisao == Decisao.DESCARTAR
    assert r.motivo == "telefone_invalido"


def test_resposta_automatica_vence_regra_de_conteudo():
    # "ok" tem só 2 letras (seria "sem_conteudo"), mas é confirmação válida.
    assert preparar(TEL, "ok").decisao == Decisao.RESPONDER


# ===========================================================================
# [ESTADO] mensagens duplicadas
# ===========================================================================
def test_mensagem_repetida_e_descartada():
    assert preparar(TEL, "Fui cobrado duas vezes").decisao == Decisao.PROCESSAR
    r = preparar(TEL, "Fui cobrado duas vezes")
    assert r.decisao == Decisao.DESCARTAR
    assert r.motivo == "mensagem_duplicada"


def test_duplicada_ignora_maiuscula_acento_e_pontuacao():
    preparar(TEL, "Não consigo acessar!")
    r = preparar(TEL, "nao consigo acessar")
    assert r.motivo == "mensagem_duplicada"


def test_mesma_mensagem_de_telefones_diferentes_nao_e_duplicada():
    # O histórico é por telefone: clientes diferentes não se afetam.
    assert preparar("5519999999999", "Fui cobrado duas vezes").decisao == Decisao.PROCESSAR
    assert preparar("5511988888888", "Fui cobrado duas vezes").decisao == Decisao.PROCESSAR


# ===========================================================================
# [ESTADO + LIMITE] limite de mensagens por minuto
# ===========================================================================
def _mensagem_distinta(i: int) -> str:
    return f"problema numero {i}"


def test_limite_por_minuto_bloqueia_a_mensagem_seguinte():
    # [LIMITE] as 5 primeiras passam; a 6ª é bloqueada.
    for i in range(pre.LIMITE_MSGS):
        assert preparar(TEL, _mensagem_distinta(i)).decisao == Decisao.PROCESSAR

    r = preparar(TEL, _mensagem_distinta(99))
    assert r.decisao == Decisao.DESCARTAR
    assert r.motivo == "limite_de_mensagens"


def test_limite_por_minuto_e_por_telefone():
    for i in range(pre.LIMITE_MSGS):
        preparar(TEL, _mensagem_distinta(i))
    # Outro cliente não é afetado pelo limite do primeiro.
    assert preparar("5511988888888", "problema numero 0").decisao == Decisao.PROCESSAR


# ===========================================================================
# [TEMPO / MOCK] a janela de 60s expira
# Troca o relógio do módulo por um falso, para "viajar no tempo" sem esperar.
# ===========================================================================
@pytest.fixture
def relogio(monkeypatch):
    agora = {"t": 1000.0}
    monkeypatch.setattr(pre, "time", SimpleNamespace(monotonic=lambda: agora["t"]))
    return agora


def test_duplicada_deixa_de_valer_depois_da_janela(relogio):
    preparar(TEL, "Fui cobrado duas vezes")

    relogio["t"] += pre.JANELA_S - 1      # 59s depois: ainda é duplicada
    assert preparar(TEL, "Fui cobrado duas vezes").motivo == "mensagem_duplicada"

    relogio["t"] += 2                     # 61s depois: janela expirou
    assert preparar(TEL, "Fui cobrado duas vezes").decisao == Decisao.PROCESSAR


def test_limite_por_minuto_zera_depois_da_janela(relogio):
    for i in range(pre.LIMITE_MSGS):
        preparar(TEL, _mensagem_distinta(i))
    assert preparar(TEL, "outra mensagem aqui").motivo == "limite_de_mensagens"

    relogio["t"] += pre.JANELA_S + 1      # passou a janela
    assert preparar(TEL, "outra mensagem aqui").decisao == Decisao.PROCESSAR


# ===========================================================================
# [REGRA DE NEGÓCIO + ESTADO] só mensagens que vão para a IA consomem a cota
# Cliente que manda "oi", "ok" ou emoji várias vezes não pode ser bloqueado
# nem ter o limite gasto com isso.
# ===========================================================================
def test_respostas_automaticas_e_descartes_nao_consomem_o_limite():
    for _ in range(10):
        preparar(TEL, "oi")
        preparar(TEL, "👍")
    assert preparar(TEL, "Fui cobrado duas vezes").decisao == Decisao.PROCESSAR


def test_duplicadas_nao_consomem_o_limite():
    preparar(TEL, "Fui cobrado duas vezes")
    for _ in range(10):
        preparar(TEL, "Fui cobrado duas vezes")      # todas duplicadas
    # Ainda há 4 vagas na cota (1 usada de 5).
    for i in range(pre.LIMITE_MSGS - 1):
        assert preparar(TEL, _mensagem_distinta(i)).decisao == Decisao.PROCESSAR
