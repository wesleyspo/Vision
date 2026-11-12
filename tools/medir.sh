#!/bin/sh
# Mede a leitura em laço. Não grava imagem.
set -eu
raiz=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
export PYTHONPATH="$raiz/src${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m vision "$@"
