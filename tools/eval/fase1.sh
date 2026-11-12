#!/bin/sh
# Repete a contagem verificada da fase 1. Não grava imagem.
set -eu
raiz=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
exec "$raiz/tools/contar.sh" \
  "$raiz/data/videos/diurno-pexels-39561043.mp4" \
  --cena "$raiz/config/cenas/diurno.yaml" \
  --modelo small \
  "$@"
