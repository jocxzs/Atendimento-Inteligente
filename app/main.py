from fastapi import FastAPI

from app.routers import mensagens

app = FastAPI(title="Atendimento Inteligente WhatsApp")
app.include_router(mensagens.router)


@app.get("/health")
def health():
    return {"status": "ok"}