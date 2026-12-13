# Token do setor nas mutations (ADR-010): só quem tem o token do setor altera os dados dele.

import os
import secrets

import strawberry

TOKEN_SETOR = os.getenv("TOKEN_SETOR", "")


def exigir_token_do_setor(info: strawberry.Info) -> None:
    cabecalho = info.context["request"].headers.get("authorization", "")
    if not TOKEN_SETOR or not secrets.compare_digest(cabecalho, f"Bearer {TOKEN_SETOR}"):
        raise PermissionError("token do setor ausente ou inválido")
