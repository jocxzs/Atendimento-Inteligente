from fastapi import APIRouter

from app.schemas import MensagemEntrada, AtendimentoSaida
from app.services.ia_service import analisar_mensagem

router = APIRouter(prefix="/mensagens", tags=["mensagens"])


@router.post("", response_model=AtendimentoSaida)
def receber_mensagem(msg: MensagemEntrada):
    analise = analisar_mensagem(msg.texto)
    return AtendimentoSaida(
        telefone=msg.telefone,
        mensagem_original=msg.texto,
        analise=analise,
    )