from fastapi import APIRouter

from app.schemas import MensagemEntrada, AtendimentoSaida, StatusProcessamento
from app.services.ia_service import analisar_mensagem
from app.services.pre_processamento import Decisao, preparar

router = APIRouter(prefix="/mensagens", tags=["mensagens"])


@router.post("", response_model=AtendimentoSaida)
def receber_mensagem(msg: MensagemEntrada):
    prep = preparar(msg.telefone, msg.texto)

    if prep.decisao == Decisao.DESCARTAR:
        return AtendimentoSaida(
            telefone=msg.telefone,
            mensagem_original=msg.texto,
            status=StatusProcessamento.DESCARTADO,
            motivo=prep.motivo,
        )

    if prep.decisao == Decisao.RESPONDER:
        return AtendimentoSaida(
            telefone=prep.telefone,
            mensagem_original=msg.texto,
            status=StatusProcessamento.RESPOSTA_AUTOMATICA,
            motivo=prep.motivo,
            resposta_automatica=prep.resposta,
        )

    analise = analisar_mensagem(prep.texto_limpo)
    return AtendimentoSaida(
        telefone=prep.telefone,
        mensagem_original=msg.texto,
        status=StatusProcessamento.ANALISADO,
        analise=analise,
    )