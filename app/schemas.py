from enum import Enum
from pydantic import BaseModel, Field


class Departamento(str, Enum):
    FINANCEIRO = "financeiro"
    SUPORTE_TECNICO = "suporte_tecnico"
    CANCELAMENTO = "cancelamento"
    OUTROS = "outros"


class Urgencia(str, Enum):
    BAIXA = "baixa"
    MEDIA = "media"
    ALTA = "alta"


class Sentimento(str, Enum):
    POSITIVO = "positivo"
    NEUTRO = "neutro"
    IRRITADO = "irritado"


class MensagemEntrada(BaseModel):
    telefone: str = Field(..., examples=["5519999999999"])
    texto: str = Field(..., min_length=1)


class AnaliseIA(BaseModel):
    departamento: Departamento
    categoria: str
    urgencia: Urgencia
    sentimento: Sentimento
    resumo: str
    resposta_sugerida: str
    confianca: float = Field(..., ge=0, le=1)


class StatusProcessamento(str, Enum):
    ANALISADO = "analisado"
    RESPOSTA_AUTOMATICA = "resposta_automatica"
    DESCARTADO = "descartado"


class AtendimentoSaida(BaseModel):
    telefone: str
    mensagem_original: str
    status: StatusProcessamento
    motivo: str | None = None
    resposta_automatica: str | None = None
    analise: AnaliseIA | None = None