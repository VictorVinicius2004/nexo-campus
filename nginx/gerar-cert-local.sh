#!/bin/sh
# Gera um certificado autoassinado para o ambiente local (e fallback na AWS).
# Uso: sh nginx/gerar-cert-local.sh [pasta_destino]   (padrão: nginx/certs)
set -e
DESTINO="${1:-$(dirname "$0")/certs}"
mkdir -p "$DESTINO"
openssl req -x509 -nodes -newkey rsa:2048 -days 30 \
  -subj "/CN=localhost" \
  -keyout "$DESTINO/privkey.pem" -out "$DESTINO/fullchain.pem"
echo "Certificado criado em $DESTINO"
