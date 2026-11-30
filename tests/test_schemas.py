"""
Testes do contrato do JSON (app/schemas.py).

Tipos de teste usados neste arquivo:
  [CONTRATO]       garante que o formato do JSON não muda sem querer
  [VALIDAÇÃO]      a entrada/saída inválida é rejeitada pelo Pydantic
  [PARAMETRIZADO]  o mesmo teste com vários valores
  [LIMITE]         valores nas bordas (confiança 0 e 1)

Importante para a integração com o Gemini: o mesmo AnaliseIA vai validar
a resposta da IA. Se a IA devolver algo fora do contrato, estes testes
mostram exatamente o que será rejeitado.
"""
import pytest
from pydantic import ValidationError

from app.schemas import (
    AnaliseIA,
    AtendimentoSaida,
    Departamento,
    MensagemEntrada,
    StatusProcessamento,
)

ANALISE_OK = {
    "departamento": "financeiro",
    "categoria": "cobranca_indevida",
    "urgencia": "alta",
    "sentimento": "irritado",
    "resumo": "Cobrança duplicada.",
    "resposta_sugerida": "Vamos verificar a cobrança.",
    "confianca": 0.9,
}


# ---------------------------------------------------------------------------
# [CONTRATO] lista de departamentos
# Se você adicionar/remover um departamento, este teste falha DE PROPÓSITO:
# atualize a lista abaixo para confirmar que a mudança foi intencional.
# ---------------------------------------------------------------------------
def test_departamentos_do_contrato():
    assert {d.value for d in Departamento} == {
        "financeiro", "suporte_tecnico", "cancelamento", "outros",
    }


# ---------------------------------------------------------------------------
# [VALIDAÇÃO] AnaliseIA: o que a IA devolve
# ---------------------------------------------------------------------------
def test_analise_valida_e_aceita():
    analise = AnaliseIA(**ANALISE_OK)
    assert analise.departamento == Departamento.FINANCEIRO


@pytest.mark.parametrize("confianca", [0, 1])
def test_confianca_nos_limites_e_aceita(confianca):
    # [LIMITE] 0 e 1 estão dentro do intervalo permitido.
    assert AnaliseIA(**{**ANALISE_OK, "confianca": confianca}).confianca == confianca


@pytest.mark.parametrize("confianca", [-0.01, 1.01, 5])
def test_confianca_fora_do_intervalo_e_rejeitada(confianca):
    # [LIMITE] logo fora da borda: a IA não pode inventar confiança 1.01.
    with pytest.raises(ValidationError):
        AnaliseIA(**{**ANALISE_OK, "confianca": confianca})


@pytest.mark.parametrize(
    "campo, valor_invalido",
    [
        ("departamento", "vendas"),     # departamento que não existe
        ("urgencia", "urgentissima"),   # fora do enum
        ("sentimento", "feliz"),        # fora do enum
    ],
)
def test_valor_fora_do_enum_e_rejeitado(campo, valor_invalido):
    # Garante que a IA não consegue rotear para um setor inventado.
    with pytest.raises(ValidationError):
        AnaliseIA(**{**ANALISE_OK, campo: valor_invalido})


def test_campo_obrigatorio_ausente_e_rejeitado():
    incompleto = {k: v for k, v in ANALISE_OK.items() if k != "resposta_sugerida"}
    with pytest.raises(ValidationError):
        AnaliseIA(**incompleto)


# ---------------------------------------------------------------------------
# [VALIDAÇÃO] MensagemEntrada: o que o cliente/webhook envia
# ---------------------------------------------------------------------------
def test_mensagem_com_texto_vazio_e_rejeitada():
    with pytest.raises(ValidationError):
        MensagemEntrada(telefone="5519999999999", texto="")


def test_mensagem_sem_telefone_e_rejeitada():
    with pytest.raises(ValidationError):
        MensagemEntrada(texto="Fui cobrado duas vezes")


# ---------------------------------------------------------------------------
# [CONTRATO] AtendimentoSaida: a resposta da API
# ---------------------------------------------------------------------------
def test_saida_sem_analise_e_valida_para_descartes_e_respostas_automaticas():
    # Quando a IA não é chamada, "analise" fica vazio (None).
    saida = AtendimentoSaida(
        telefone="5519999999999",
        mensagem_original="oi",
        status=StatusProcessamento.RESPOSTA_AUTOMATICA,
        resposta_automatica="Olá!",
    )
    assert saida.analise is None
