import re
import time
import unicodedata
from collections import defaultdict, deque
from dataclasses import dataclass
from enum import Enum

#   pre processamento.py faz o tratamento inicial das mensagens pra que a IA nao consuma tokens com coisas desnecessárias,
#   como links, emojis, caracteres especiais, etc. Normaliza os dados da mensagem do cliente.
#   Regras de negócio para descartar mensagens duplicadas, mensagens sem conteúdo, mensagens com limite de caracteres, etc.


MAX_CARACTERES = 1000
MIN_LETRAS = 3
JANELA_S = 60      # janela para duplicadas e limite de mensagens
LIMITE_MSGS = 5    # máx. de mensagens por telefone na janela


#dados de respostas automáticas
RESPOSTAS_AUTOMATICAS = {
    "saudacao": (
        {"oi", "ola", "bom dia", "boa tarde", "boa noite", "e ai", "eae"},
        "Olá! Conte qual problema você teve que vamos encaminhar para o setor certo.",
    ),
    "agradecimento": (
        {"obrigado", "obrigada", "muito obrigado", "muito obrigada",
         "valeu", "vlw", "brigado", "brigada"},
        "Por nada! Se precisar de mais alguma coisa, é só chamar.",
    ),
    "confirmacao": (
        {"ok", "okay", "blz", "beleza", "certo", "entendi", "combinado"},
        "Certo! Qualquer coisa estamos por aqui.",
    ),
}

_LOOKUP = {
    frase: (motivo, resposta)
    for motivo, (frases, resposta) in RESPOSTAS_AUTOMATICAS.items()
    for frase in frases
}

# telefone -> fila de (instante, chave da mensagem)
_historico: dict[str, deque] = defaultdict(deque)


class Decisao(str, Enum):
    PROCESSAR = "processar"
    RESPONDER = "responder"
    DESCARTAR = "descartar"


@dataclass
class Resultado:
    decisao: Decisao
    telefone: str = ""
    texto_limpo: str = ""
    motivo: str | None = None
    resposta: str | None = None


def normalizar_telefone(telefone: str) -> str | None:
    digitos = re.sub(r"\D", "", telefone)
    if len(digitos) in (10, 11):          # sem DDI
        digitos = "55" + digitos
    if len(digitos) in (12, 13) and digitos.startswith("55"):
        return digitos
    return None


def normalizar_texto(texto: str) -> str:
    texto = unicodedata.normalize("NFKC", texto)
    texto = "".join(c for c in texto if c.isprintable() or c.isspace())
    texto = re.sub(r"https?://\S+|www\.\S+", " ", texto)       # remove links
    texto = re.sub(r"([^\W\d_])\1{3,}", r"\1\1\1", texto)      # soooocorro -> soooorro
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto[:MAX_CARACTERES]


def _chave(texto: str) -> str:
    """Forma comparável: minúscula, sem acento, sem pontuação."""
    nfd = unicodedata.normalize("NFD", texto.lower())
    sem_acento = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", "", sem_acento)).strip()


def _sem_conteudo(texto: str) -> bool:
    letras = re.findall(r"[^\W\d_]", texto.lower())
    return len(letras) < MIN_LETRAS or len(set(letras)) < 2


def _checar_limites(telefone: str, chave: str) -> str | None:
    agora = time.monotonic()
    fila = _historico[telefone]
    while fila and agora - fila[0][0] > JANELA_S:
        fila.popleft()
    if any(k == chave for _, k in fila):
        return "mensagem_duplicada"
    if len(fila) >= LIMITE_MSGS:
        return "limite_de_mensagens"
    fila.append((agora, chave))
    return None


def preparar(telefone: str, texto: str) -> Resultado:
    tel = normalizar_telefone(telefone)
    if tel is None:
        return Resultado(Decisao.DESCARTAR, motivo="telefone_invalido")

    limpo = normalizar_texto(texto)
    chave = _chave(limpo)

    if chave in _LOOKUP:
        motivo, resposta = _LOOKUP[chave]
        return Resultado(Decisao.RESPONDER, tel, limpo, motivo, resposta)

    if _sem_conteudo(limpo):
        return Resultado(Decisao.DESCARTAR, tel, limpo, "sem_conteudo")

    motivo = _checar_limites(tel, chave)
    if motivo:
        return Resultado(Decisao.DESCARTAR, tel, limpo, motivo)

    return Resultado(Decisao.PROCESSAR, tel, limpo)