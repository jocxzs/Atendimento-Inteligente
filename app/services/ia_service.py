from app.schemas import (
    AnaliseIA, Departamento, Urgencia, Sentimento,
)
from google import genai
from google.genai import types
from app.config import settings


def analisar_mensagem(texto: str) -> AnaliseIA:
    # 1. Inicializa o cliente (com 'C' maiúsculo)
    # Se a chave não estiver na variável de ambiente GEMINI_API_KEY, passe api_key=settings.gemini_api_key
    client = genai.Client(api_key=settings.gemini_api_key)

    # 2. Faz a chamada passando o schema do Pydantic diretamente em 'config'
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=f"Analise a seguinte mensagem de atendimento ao cliente: {texto}",
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=AnaliseIA,  # O SDK lê automaticamente os campos e Enums do seu BaseModel
        ),
    )
    # 3. O SDK já retorna o objeto validado em 'response.parsed'
    return response.parsed