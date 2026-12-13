FROM python:3.14-slim

# uv copiado da imagem oficial: instala as dependências exatamente como no uv.lock.
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv

WORKDIR /app

# Primeiro só as dependências: essa camada fica em cache enquanto o uv.lock não mudar.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Depois o código, que muda com frequência.
COPY . .

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
