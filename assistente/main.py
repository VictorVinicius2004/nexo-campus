#Serviço Assistente: interpreta perguntas e redige respostas com IA.

import os

from fastapi import FastAPI

SERVICO = "assistente"
INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")

app = FastAPI(title=f"Nexo Campus: {SERVICO}")

@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "servico": SERVICO, "instancia": INSTANCIA_ID}
