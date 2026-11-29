from fastapi import FastAPI

from app.routers import mensagens

app = FastAPI(title="Atendimento Inteligente WhatsApp")
app.include_router(mensagens.router)


@app.get("/", include_in_schema=False)
def raiz():
    return {
        "servico": "Atendimento Inteligente WhatsApp",
        "status": "online",
        "documentacao": "/docs",
        "endpoints": {
            "enviar_mensagem": "POST /mensagens",
            "health": "GET /health",
        },
    }


@app.get("/health")
def health():
    return {"status": "ok"}