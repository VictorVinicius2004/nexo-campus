# Serviço acadêmico: simula um serviço que expõe dados públicos de uma biblioteca do campus

import os

from fastapi import FastAPI

SERVICO = "academico"
INSTANCIA_ID = os.getenv("INSTANCIA_ID", "local")

app = FastAPI(title=f"Nexo Campus: {SERVICO}")

@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "servico": SERVICO, "instancia": INSTANCIA_ID}
