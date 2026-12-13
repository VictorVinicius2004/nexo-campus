# Serviço da Biblioteca: acervo, horários e regras de empréstimo.

import os

from fastapi import FastAPI

SERVICO = "biblioteca"
INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")

app = FastAPI(title=f"Nexo Campus: {SERVICO}")

@app.get("/health")
async def health() -> dict:
    """Responde se o processo está vivo e identifica qual instância respondeu."""
    return {"status": "ok", "servico": SERVICO, "instancia": INSTANCIA_ID}
