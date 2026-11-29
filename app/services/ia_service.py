from app.schemas import (
    AnaliseIA, Departamento, Urgencia, Sentimento,
)


def analisar_mensagem(texto: str) -> AnaliseIA:
    # TODO (Parte 4): trocar por chamada ao Gemini com saída estruturada
    return AnaliseIA(
        departamento=Departamento.OUTROS,
        categoria="nao_classificado",
        urgencia=Urgencia.MEDIA,
        sentimento=Sentimento.NEUTRO,
        resumo=texto[:100],
        resposta_sugerida="Olá! Recebemos sua mensagem e vamos te ajudar em breve.",
        confianca=0.0,
    )